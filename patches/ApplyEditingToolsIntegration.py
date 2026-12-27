"""Keep optional editing integration out of the APK until its APIs are reconciled.

The prototype partial currently has non-partial declarations, duplicate handlers,
and ImageSharp dependencies not present in the mobile project. Injecting it breaks
APK compilation. Existing editor sources remain untouched.
"""
print("Optional editing integration skipped: incompatible prototype partial disabled to keep APK build compilable.")
