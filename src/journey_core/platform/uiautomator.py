"""Android's UiAutomator dump turned into a flat list of elements.

Four things real apps do that a naive reader gets wrong are handled here:
- a row's label often sits in a child TextView: clickable nodes take their children's text
  (and so does a node that is focusable without being a list: TalkBack stops on it as one
  item, and a focusable child inside a row is its own item, not part of the row's name)
- menu and list items say clickable="false" although tapping them works (AdapterView)
- Jetpack Compose puts a button's text beside the tappable box, not inside it: a nameless
  tappable box takes the text that lies inside its area (but never text of another layer:
  an article under a drawer's rows is not part of their names)
- a text field's hint ("Search") is what an empty field shows and what TalkBack reads. A
  native field gives it as its text; Flutter gives it apart (`hint`): it is read as the
  empty field's text too

`parse(xml)` gives the elements; `screen_from_dump(xml, png)` gives a whole look at the
screen (`Observation`) from the file `adb shell uiautomator dump` writes, so a tool can
judge a screen it did not capture itself.
"""

import re
import xml.etree.ElementTree as ET
from collections import Counter

from journey_core.platform.android import ANDROID
from journey_core.screen import Element, Observation

_EDITABLE = re.compile(r"EditText|TextField|SearchView|AutoComplete", re.I)
_ADAPTER_VIEWS = ("ListView", "GridView", "DropDownListView", "ExpandableListView")
_NUMBERS = re.compile(r"\d+")


def _bounds(raw: str) -> tuple[int, int, int, int]:
    n = [int(v) for v in _NUMBERS.findall(raw or "")[:4]]
    return (n[0], n[1], n[2], n[3]) if len(n) == 4 else (0, 0, 0, 0)


def parse(xml: str) -> list[Element]:
    """Flatten a UiAutomator XML dump into elements, in document order."""
    try:
        root = ET.fromstring(xml)  # noqa: S314
    except ET.ParseError:
        return []
    out: list[Element] = []
    owned: set[int] = set()        # text nodes whose text was given to a clickable parent

    def walk(node: ET.Element, owner: Element | None, in_list: bool, adapter: bool) -> None:
        el = None
        if node.tag == "node":
            a = node.attrib
            cls = a.get("class", "")
            el = Element(
                index=len(out), cls=cls,
                text=a.get("text", "") or (a.get("hint", "") if _EDITABLE.search(cls) else ""),
                desc=a.get("content-desc", ""), resource_id=a.get("resource-id", ""),
                package=a.get("package", ""), bounds=_bounds(a.get("bounds", "")),
                clickable=a.get("clickable") == "true",
                long_clickable=a.get("long-clickable") == "true",
                scrollable=a.get("scrollable") == "true",
                checkable=a.get("checkable") == "true", checked=a.get("checked") == "true",
                enabled=a.get("enabled", "true") == "true",
                focused=a.get("focused") == "true", focusable=a.get("focusable") == "true",
                password=a.get("password") == "true",
                selected=a.get("selected") == "true",
                editable=bool(_EDITABLE.search(cls)), in_list=in_list or adapter)
            if adapter and not el.clickable and el.enabled:
                el.clickable = True              # an item of a ListView or a menu drop-down
            out.append(el)
            if owner is not None and not _reads_itself(el):
                text = (el.text or el.desc).strip()
                if text:
                    owner.child_text.append(text)
                    owned.add(el.index)
                    el.owner = owner.index
        next_owner = el if el is not None and _reads_itself(el) else owner
        is_list = el is not None and el.scrollable
        is_adapter = el is not None and any(
            el.cls.endswith(c) or f"${c}" in el.cls for c in _ADAPTER_VIEWS)
        for child in node:
            walk(child, next_owner, in_list or is_list, is_adapter)

    walk(root, None, False, False)
    _name_by_area(out, owned)
    return out


def mark_hidden(elements: list[Element], heard_xml: str) -> int:
    """Mark the elements the app keeps from screen readers; gives back how many.

    A full dump lists every view, also those with importantForAccessibility="no" (a closed
    side menu, the page behind a panel). `heard_xml` is a second dump of the same screen,
    compressed: Android leaves those views out of it, as it does for TalkBack. What has
    words or can be used and is missing there is `hidden`.

    The elements stay in the list: a tap can still land on one, so the walker's guard must
    see it. When the two dumps have nothing in common the second says nothing about this
    screen (it moved on between the two), and nothing is marked."""
    left = Counter(_same(e) for e in parse(heard_xml))
    missing = []
    for e in elements:
        if left[_same(e)] > 0:
            left[_same(e)] -= 1
        else:
            missing.append(e)
    if len(missing) == len(elements):
        return 0
    marked = [e for e in missing if e.text.strip() or e.desc.strip() or e.clickable
              or e.long_clickable or e.editable or e.checkable or e.focusable]
    for e in marked:
        e.hidden = True
    return len(marked)


def _same(e: Element) -> tuple[object, ...]:
    return e.cls, e.resource_id, e.bounds, e.text, e.desc


def _reads_itself(el: Element) -> bool:
    """A screen reader stops on this node as one item and reads its children's text with
    it: it can be pressed, or it takes focus and is not a scrolling list."""
    return el.clickable or (el.focusable and not ANDROID.is_scroller(el))


def _name_by_area(elements: list[Element], owned: set[int]) -> None:
    """Give a nameless tappable box the text of plain elements lying inside it (Compose).

    Text is part of a box's name only when the two are on one layer. So a box that has a
    name from its own children takes no more (a drawer's row lying over an article), and
    a box takes no text listed before the layer the box is in: something listed between
    the two that holds the box and lies over the text (the drawer, or the page under a
    tooltip's window)."""
    tappable = [e for e in elements if (e.clickable or e.long_clickable) and e.area > 0]
    if not tappable:
        return
    nameless = {b.index for b in tappable if not b.label.strip()}

    def under_its_layer(t: Element, box: Element) -> bool:
        x1, y1, x2, y2 = box.bounds
        return any(d.contains(*t.center) and d.bounds[0] <= x1 and d.bounds[1] <= y1
                   and x2 <= d.bounds[2] and y2 <= d.bounds[3]
                   for d in elements[t.index + 1:box.index])

    too_big = max(e.area for e in elements) * 0.6     # a dialog's outside is not a button
    for t in elements:
        text = (t.text or t.desc).strip()
        if not text or t.clickable or t.index in owned or t.area <= 0:
            continue
        cx, cy = t.center
        boxes = [b for b in tappable
                 if b.package == t.package and b.area < too_big and b.contains(cx, cy)]
        if boxes:
            box = min(boxes, key=lambda b: b.area)
            if box.index in nameless and not under_its_layer(t, box):
                box.child_text.append(text)
                t.owner = box.index


def screen_from_dump(xml: str, png: bytes = b"") -> Observation:
    """A look at the screen from a UiAutomator dump (and its screenshot, when there is
    one). The app in front is taken to be the package most of the screen's elements
    belong to, and the screen's size the far corner of the largest element. What a dump
    does not hold stays unknown: the keyboard, the density, other apps' windows."""
    elements = parse(xml)
    packages: dict[str, int] = {}
    for el in elements:
        if el.package:
            packages[el.package] = packages.get(el.package, 0) + max(el.area, 1)
    foreground = max(packages, key=lambda name: packages[name]) if packages else ""
    width = max((el.bounds[2] for el in elements), default=0)
    height = max((el.bounds[3] for el in elements), default=0)
    return Observation(png=png, elements=tuple(elements), foreground=foreground,
                       size=(width, height))
