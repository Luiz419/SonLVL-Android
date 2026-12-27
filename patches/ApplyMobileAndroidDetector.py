#!/usr/bin/env python3
"""Force Android identification in upstream Lua OS detection for the MAUI NLua runtime."""
from pathlib import Path

main = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent / "MainPage.cs"
s = main.read_text(encoding="utf-8")
start = s.index("    private async Task BuildRom()")
end = s.index("    private static async Task WriteWithBackup(", start)
method = s[start:end]

marker = "            // Recognize common shell entrypoints and the Lua entrypoints used by"
block = r'''            // Android's uname can report "Linux"; force Android for the embedded NLua runtime.
            string mobileOsDetector = Path.Combine(destination, "build_tools", "lua", "get_os_name.lua");
            if (File.Exists(mobileOsDetector))
            {
                string mobileDetectorText = await File.ReadAllTextAsync(mobileOsDetector);
                const string lowercaseOsLine = "    raw_os_name = (raw_os_name):lower()";
                const string androidOsLine = "    if SONLVL_MOBILE_ANDROID then raw_os_name = 'android' end\\n" + lowercaseOsLine;
                if (mobileDetectorText.Contains(lowercaseOsLine, StringComparison.Ordinal)
                    && !mobileDetectorText.Contains("if SONLVL_MOBILE_ANDROID then", StringComparison.Ordinal))
                {
                    mobileDetectorText = mobileDetectorText.Replace(lowercaseOsLine, androidOsLine, StringComparison.Ordinal);
                    await File.WriteAllTextAsync(mobileOsDetector, mobileDetectorText);
                }
            }

'''
if "string mobileOsDetector = Path.Combine(destination" not in method:
    if method.count(marker) != 1:
        raise SystemExit("Marcador para patch do detector Lua não encontrado.")
    method = method.replace(marker, block + marker, 1)

s = s[:start] + method + s[end:]
main.write_text(s, encoding="utf-8")
print("Detector Lua alterado para identificar Android e escolher Android-aarch64.")
