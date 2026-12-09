"""Platform profiles: what differs from Android to iOS, so the rest of journey need not
say it.

- `PlatformProfile`: ids, system packages, dialogs, kinds of control, touch target, the
  back button, for one platform
- `ANDROID`, `IOS`: the two profiles; `profile_for("android")` picks one by name
- `Toolkit`: one UI toolkit's habits (Jetpack Compose, XML Views, SwiftUI, UIKit)

Depends on: journey_core.screen and journey_core.errors.
"""

from journey_core.errors import ConfigError
from journey_core.platform.android import ANDROID, COMPOSE, VIEWS
from journey_core.platform.ios import IOS, SWIFTUI, UIKIT
from journey_core.platform.profile import PlatformProfile, Toolkit

PROFILES = {p.name: p for p in (ANDROID, IOS)}


class UnknownPlatformError(ConfigError, ValueError):
    """No profile by that name. A ConfigError like every setup mistake; still a ValueError,
    as it was in 0.1.0, so code that caught that keeps working."""


def profile_for(name: str) -> PlatformProfile:
    """The profile of the platform called `name` ("android", "ios")."""
    try:
        return PROFILES[name.lower()]
    except KeyError:
        raise UnknownPlatformError(f"no platform profile for {name!r}: one of "
                                  f"{', '.join(PROFILES)}") from None


__all__ = ["ANDROID", "COMPOSE", "IOS", "PROFILES", "SWIFTUI", "UIKIT", "VIEWS",
           "PlatformProfile", "Toolkit", "UnknownPlatformError", "profile_for"]
