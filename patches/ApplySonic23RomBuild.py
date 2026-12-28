#!/usr/bin/env python3
"""Estende o compilador Android ARM64 para Sonic 1, Sonic 2 e Sonic 3 & Knuckles.

Requer que a disassembly tenha build_tools/Android-aarch64/asl e p2bin
(os mesmos binários ARM64 já usados no Sonic 1).
"""
from pathlib import Path

main = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent / "MainPage.cs"
s = main.read_text(encoding="utf-8-sig")

if "using System.Diagnostics;" not in s:
    idx = s.find("namespace ")
    if idx < 0:
        raise SystemExit("namespace não encontrado")
    s = s[:idx] + "using System.Diagnostics;\n" + s[idx:]

start = s.index("    private async Task BuildRom()")
end = s.index("    private static async Task WriteWithBackup(", start)

method = r'''    private async Task BuildRom()
    {
        if (_loadedProject is null)
        {
            await DisplayAlert("Compilar ROM", "Abra primeiro uma disassembly (Sonic 1, 2 ou 3K).", "OK");
            return;
        }

        string version = _loadedProject.GameVersion ?? "";
        bool isS1 = version.Equals("S1", StringComparison.OrdinalIgnoreCase);
        bool isS2 = version.Equals("S2", StringComparison.OrdinalIgnoreCase) || version.Equals("S2NA", StringComparison.OrdinalIgnoreCase);
        bool isS3K = version.Equals("S3K", StringComparison.OrdinalIgnoreCase)
                  || version.Equals("SKC", StringComparison.OrdinalIgnoreCase)
                  || version.Equals("S3", StringComparison.OrdinalIgnoreCase);

        if (!isS1 && !isS2 && !isS3K)
        {
            await DisplayAlert("Compilador", $"Versão não suportada para compilação integrada: {version}", "OK");
            return;
        }

        try
        {
            if (Unsaved) await SaveProjectChanges();
            if (Unsaved) return;

            string root = FindDisassemblyRoot(_loadedProject.ConfigPath, isS1, isS2, isS3K);
            string tools = Path.Combine(root, "build_tools", "Android-aarch64");
            string aslPath = Path.Combine(tools, "asl");
            string p2binPath = Path.Combine(tools, "p2bin");

            string? nativeDir = Android.App.Application.Context.ApplicationInfo?.NativeLibraryDir;
            if (string.IsNullOrWhiteSpace(nativeDir))
                throw new InvalidOperationException("O Android não informou NativeLibraryDir.");
            string luaPath = Path.Combine(nativeDir, "liblua.so");

            if (!File.Exists(aslPath) || !File.Exists(p2binPath))
                throw new FileNotFoundException("A disassembly precisa conter build_tools/Android-aarch64/asl e p2bin (binários ARM64 Android).");
            if (!IsAndroidArm64Elf(aslPath) || !IsAndroidArm64Elf(p2binPath))
                throw new InvalidDataException("ASL/P2BIN não são executáveis ELF ARM64 Android válidos.");
            if (!File.Exists(luaPath))
                throw new FileNotFoundException("Lua ARM64 (liblua.so) não está no APK.", luaPath);
            if (!File.Exists("/system/bin/linker64"))
                throw new FileNotFoundException("Linker Android ARM64 ausente.");

            // Escolhe o script e o nome da ROM
            string buildScript;
            string romName;
            string title;

            if (isS1)
            {
                buildScript = "build.lua";
                romName = "s1built.bin";
                title = "Sonic 1";
            }
            else if (isS2)
            {
                buildScript = "build.lua";
                romName = "s2built.bin";
                title = "Sonic 2";
            }
            else
            {
                // S3K: tenta o script mais completo primeiro
                if (File.Exists(Path.Combine(root, "buildS3Complete.lua")))
                {
                    buildScript = "buildS3Complete.lua";
                    romName = "sonic3k.bin";
                    title = "Sonic 3 & Knuckles";
                }
                else if (File.Exists(Path.Combine(root, "buildS3.lua")))
                {
                    buildScript = "buildS3.lua";
                    romName = "s3built.bin";
                    title = "Sonic 3";
                }
                else if (File.Exists(Path.Combine(root, "buildSK.lua")))
                {
                    buildScript = "buildSK.lua";
                    romName = "skbuilt.bin";
                    title = "Sonic & Knuckles";
                }
                else
                {
                    buildScript = "build.lua";
                    romName = "s3built.bin";
                    title = "Sonic 3 & Knuckles";
                }
            }

            string wrapperPath = Path.Combine(FileSystem.CacheDirectory, "sonlvl-android-wrapper.lua");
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
                "    print(\"[SonLVL Android] \" .. command)",
                "    return original_execute(command)",
                "end",
                $"dofile(root .. \"/{buildScript}\")"
            }) + "\n";

            await File.WriteAllTextAsync(wrapperPath, wrapper, System.Text.Encoding.UTF8);

            bool confirm = await DisplayAlert(
                $"Compilar {title}",
                $"Script: {buildScript}\nROM esperada: {romName}\n\nContinuar?",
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
            if (!process.Start())
                throw new InvalidOperationException("Não foi possível iniciar o Lua ARM64.");

            var stdoutTask = process.StandardOutput.ReadToEndAsync();
            var stderrTask = process.StandardError.ReadToEndAsync();
            await process.WaitForExitAsync();

            string log = (await stdoutTask + "\n" + await stderrTask).Trim();
            if (string.IsNullOrWhiteSpace(log)) log = "(sem saída)";
            if (log.Length > 18000) log = log[^18000..];

            string romPath = Path.Combine(root, romName);
            bool success = process.ExitCode == 0 && File.Exists(romPath) && new FileInfo(romPath).Length > 0;

            if (!success)
            {
                await DisplayAlert($"Compilação {title} falhou",
                    $"ExitCode: {process.ExitCode}\nROM: {romPath}\nExiste: {File.Exists(romPath)}\n\n{log}", "OK");
                return;
            }

            var rom = new FileInfo(romPath);
            await DisplayAlert($"ROM {title} compilada",
                $"Concluído!\n{rom.Name}\n{rom.Length:N0} bytes\n{rom.FullName}\n\n{log}", "OK");

            if (await DisplayAlert("Exportar ROM", $"Deseja compartilhar {rom.Name}?", "Exportar", "Agora não"))
                await Share.Default.RequestAsync(new ShareFileRequest
                {
                    Title = $"ROM {title} compilada",
                    File = new ShareFile(romPath)
                });
        }
        catch (Exception ex)
        {
            await DisplayAlert("Erro na compilação", ex.Message, "OK");
        }
    }

    private static string FindDisassemblyRoot(string configPath, bool isS1, bool isS2, bool isS3K)
    {
        DirectoryInfo? dir = new DirectoryInfo(Path.GetDirectoryName(Path.GetFullPath(configPath))!);
        for (int depth = 0; depth < 12 && dir is not null; depth++, dir = dir.Parent)
        {
            string root = dir.FullName;
            bool hasTools = File.Exists(Path.Combine(root, "build_tools", "Android-aarch64", "asl"))
                         && File.Exists(Path.Combine(root, "build_tools", "Android-aarch64", "p2bin"));
            if (!hasTools) continue;

            if (isS1 && File.Exists(Path.Combine(root, "build.lua")) && File.Exists(Path.Combine(root, "sonic.asm")))
                return root;
            if (isS2 && File.Exists(Path.Combine(root, "build.lua")) && (File.Exists(Path.Combine(root, "s2.asm")) || File.Exists(Path.Combine(root, "sonic2.asm"))))
                return root;
            if (isS3K && (File.Exists(Path.Combine(root, "buildS3.lua")) || File.Exists(Path.Combine(root, "buildS3Complete.lua")) || File.Exists(Path.Combine(root, "build.lua"))))
                return root;
        }
        throw new DirectoryNotFoundException("Raiz da disassembly não encontrada (esperava build.lua / buildS3*.lua + ferramentas Android ARM64).");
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
print("Compilador Sonic 1/2/3K ARM64 Android aplicado.")
