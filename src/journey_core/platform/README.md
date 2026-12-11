# platform

What differs from one phone platform to the next, as plain data.

| Item | What |
|---|---|
| **Takes in** | a platform name (`android`, `ios`); a screen's elements; a `uiautomator dump` XML file |
| **Gives back** | a `PlatformProfile` (ids, system packages, control kinds, touch target, typical width); a flat list of `Element`s |
| **Uses a model** | no |
| **Depends on** | `screen.py`, `errors.py` |

## Use it alone

```python
from journey_core.platform import profile_for

android = profile_for("android")
print(android.short_id("org.wikipedia:id/search"))
print(android.id_words("org.wikipedia:id/btnPublish"))
print(android.is_shared_id("android:id/button1"))   # every dialog's yes-button
print(android.units_per_pixel((1080, 2400)))         # no density saved: a guess
```

Real output:

```text
search
btn Publish
True
(0.3814814814814815, True)
```

## Reading a screen dump

`uiautomator.parse(xml)` turns the file `adb shell uiautomator dump` writes into
elements. A tappable row takes the text of its children. Real output for a search bar
(a tappable `LinearLayout` holding a `TextView`):

```text
0 FrameLayout False ''
1 LinearLayout True 'Search Wikipedia'
2 TextView False 'Search Wikipedia'
```

Columns: index, kind, clickable, label. `screen_from_dump(xml, png)` gives an `Observation`.

## Sizes and toolkits

| Platform | Touch target | Typical width (a guess when no density was saved) | Toolkits |
|---|---|---|---|
| Android | 48 dp | 412 dp | `VIEWS`, `COMPOSE` |
| iOS | 44 points | 390 points | `UIKIT`, `SWIFTUI` |

Only Android is walked today. An iOS adapter is not built yet.

## Inside

`profile.py` the types · `android.py`, `ios.py` the two profiles ·
`uiautomator.py` the screen dump reader
