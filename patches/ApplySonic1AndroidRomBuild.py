#!/usr/bin/env python3
# Workflow prerequisite: Lua 5.4 ARM64 is compiled and packaged before this patch runs.
# CI verifies the ELF interpreter and PIE type before packaging it.
# The workflow resolves PROJECT relative to GITHUB_WORKSPACE before updating the app project.
# Manifest generation registers the Android namespace once before adding extractNativeLibs.
"""Install the integrated Sonic 1 AS/Lua ARM64 ROM build runner."""
from pathlib import Path

main = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent / "MainPage.cs"
s = main.read_text(encoding="utf-8-sig")
if "using System.Diagnostics;" not in s:
    idx = s.find("namespace ")
    if idx < 0:
        raise SystemExit("namespace MainPage não encontrado")
    s = s[:idx] + "using System.Diagnostics;\n" + s[idx:]

start = s.index("    private async Task BuildRom()")
end = s.index("    private static async Task WriteWithBackup(", start)
method = r'''    private async Task BuildRom()
    {
        if (_loadedProject is null)
        {
            await DisplayAlert("Compilar ROM Sonic 1", "Abra primeiro a disassembly Sonic 1 (AS).", "OK");
            return;
        }
        if (!_loadedProject.GameVersion.Equals("S1", StringComparison.OrdinalIgnoreCase))
        {
            await DisplayAlert("Compilador Sonic 1", "Esta integração compila Sonic 1 (AS). Sonic 2 e Sonic 3K serão integrados separadamente.", "OK");
            return;
        }

        try
        {
            if (Unsaved) await SaveProjectChanges();
            if (Unsaved) return;

            string root = FindSonic1DisassemblyRoot(_loadedProject.ConfigPath);
            string tools = Path.Combine(root, "build_tools", "Android-aarch64");
            string aslPath = Path.Combine(tools, "asl");
            string p2binPath = Path.Combine(tools, "p2bin");
            string? nativeDir = Android.App.Application.Context.ApplicationInfo?.NativeLibraryDir;
            if (string.IsNullOrWhiteSpace(nativeDir))
                throw new InvalidOperationException("O Android não informou NativeLibraryDir.");
            string luaPath = Path.Combine(nativeDir, "liblua.so");

            if (!File.Exists(aslPath) || !File.Exists(p2binPath))
                throw new FileNotFoundException("A disassembly precisa conter build_tools/Android-aarch64/asl e p2bin.");
            if (!IsAndroidArm64Elf(aslPath) || !IsAndroidArm64Elf(p2binPath))
                throw new InvalidDataException("ASL/P2BIN não são executáveis ELF ARM64 Android válidos.");
            if (!File.Exists(luaPath))
                throw new FileNotFoundException("Lua ARM64 (liblua.so) não está instalado no APK.", luaPath);
            if (!File.Exists("/system/bin/linker64"))
                throw new FileNotFoundException("Linker Android ARM64 ausente: /system/bin/linker64.");

            string wrapperPath = Path.Combine(FileSystem.CacheDirectory, "sonlvl-s1-android-wrapper.lua");
            string wrapper = string.Join("\n", new[]
            {
                $"local root = {LuaString(root)}",
                "package.loaded[\"build_tools.lua.get_os_name\"] = { get_os_name = function() return \"Android\", \"aarch64\" end }",
                "local function shell_quote(value)",
                "    return \"'\" .. value:gsub(\"'\", \"'\\\\''\") .. \"'\"",
                "end",
                "local linker = \"/system/bin/linker64\"",
                $"local asl = linker .. \" \" .. shell_quote({LuaString(aslPath)})",
                $"local p2bin = linker .. \" \" .. shell_quote({LuaString(p2binPath)})",
                "local original_execute = os.execute",
                "os.execute = function(command)",
                "    if type(command) ~= \"string\" then return original_execute(command) end",
                "    command = command:gsub(\"^%s*build_tools/Android%-aarch64/asl\", asl)",
                "    command = command:gsub(\"^%s*build_tools/Android%-aarch64/p2bin\", p2bin)",
                "    print(\"[SonLVL Android executor] \" .. command)",
                "    return original_execute(command)",
                "end",
                "dofile(root .. \"/build.lua\")"
            }) + "\n";
            await File.WriteAllTextAsync(wrapperPath, wrapper, new System.Text.UTF8Encoding(false));

            bool confirm = await DisplayAlert("Compilar ROM Sonic 1",
                $"ASL ARM64 + P2BIN ARM64 + Lua 5.4 ARM64\nSaída: {Path.Combine(root, "s1built.bin")}\nA compilação será executada localmente no telefone.",
                "Compilar", "Cancelar");
            if (!confirm) return;

            var startInfo = new ProcessStartInfo
            {
                FileName = luaPath,
                WorkingDirectory = root,
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                CreateNoWindow = true
            };
            startInfo.ArgumentList.Add(wrapperPath);
            startInfo.Environment["LUA_PATH"] = root + "/?.lua;" + root + "/?/init.lua;;";
            startInfo.Environment["LUA_CPATH"] = root + "/?.so;;";

            using var process = new Process { StartInfo = startInfo };
            if (!process.Start()) throw new InvalidOperationException("Não foi possível iniciar Lua ARM64.");
            Task<string> stdoutTask = process.StandardOutput.ReadToEndAsync();
            Task<string> stderrTask = process.StandardError.ReadToEndAsync();
            await process.WaitForExitAsync();
            string log = (await stdoutTask + "\n" + await stderrTask).Trim();
            if (string.IsNullOrWhiteSpace(log)) log = "(O pipeline Lua não produziu saída.)";
            if (log.Length > 18000) log = log[^18000..];

            string romPath = Path.Combine(root, "s1built.bin");
            bool success = process.ExitCode == 0 && File.Exists(romPath) && new FileInfo(romPath).Length > 0;
            if (!success)
            {
                await DisplayAlert("Compilação Sonic 1 falhou",
                    $"ExitCode: {process.ExitCode}\nROM presente: {File.Exists(romPath)}\n\n{log}", "OK");
                return;
            }

            FileInfo rom = new FileInfo(romPath);
            await DisplayAlert("ROM Sonic 1 compilada",
                $"Concluído!\nArquivo: {rom.Name}\nTamanho: {rom.Length:N0} bytes\nLocal: {rom.FullName}\n\n{log}", "OK");
            if (await DisplayAlert("Exportar ROM", "Deseja compartilhar s1built.bin?", "Exportar", "Agora não"))
                await Share.Default.RequestAsync(new ShareFileRequest { Title = "ROM Sonic 1 compilada", File = new ShareFile(romPath) });
        }
        catch (Exception ex)
        {
            await DisplayAlert("Erro na compilação Sonic 1", ex.Message, "OK");
        }
    }

    private static string FindSonic1DisassemblyRoot(string configPath)
    {
        DirectoryInfo? dir = new DirectoryInfo(Path.GetDirectoryName(Path.GetFullPath(configPath))!);
        for (int depth = 0; depth < 10 && dir is not null; depth++, dir = dir.Parent)
        {
            string root = dir.FullName;
            if (File.Exists(Path.Combine(root, "build.lua"))
                && File.Exists(Path.Combine(root, "sonic.asm"))
                && File.Exists(Path.Combine(root, "build_tools", "Android-aarch64", "asl"))
                && File.Exists(Path.Combine(root, "build_tools", "Android-aarch64", "p2bin")))
                return root;
        }
        throw new DirectoryNotFoundException("Raiz da disassembly Sonic 1 AS não encontrada: esperava build.lua, sonic.asm e ferramentas Android ARM64.");
    }

    private static bool IsAndroidArm64Elf(string path)
    {
        byte[] h = new byte[20];
        using var stream = File.OpenRead(path);
        if (stream.Read(h, 0, h.Length) != h.Length) return false;
        ushort machine = (ushort)(h[18] | (h[19] << 8));
        return h[0] == 0x7F && h[1] == (byte)'E' && h[2] == (byte)'L' && h[3] == (byte)'F'
            && h[4] == 2 && h[5] == 1 && machine == 183;
    }

    private static string LuaString(string value) =>
        "\"" + value.Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\r", "\\r").Replace("\n", "\\n") + "\"";

'''
s = s[:start] + method + s[end:]
main.write_text(s, encoding="utf-8")
print("Compilador Sonic 1 ARM64 Android integrado.")
