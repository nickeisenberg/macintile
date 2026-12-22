"""Code that calls native macOS APIs: pyobjc, Accessibility, SkyLight.

Kept apart from the plain-Python core (layouts, groups, config, lazy commands),
which never imports from here and can be tested without a window server; the
window manager joins the two.
"""
