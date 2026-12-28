#!/usr/bin/env python3
"""Compilação local (AS/Lua ARM64) de Sonic 1, Sonic 2, Sonic 3, S&K e Sonic 3 & Knuckles.

Rodar depois de ApplySonic1AndroidRomBuild.py: substitui o BuildRom (e os
auxiliares) que só aceitava Sonic 1.
"""
from pathlib import Path

main = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent / "MainPage.cs"
s = main.read_text(encoding="utf-8-sig")

start = s.index("    private async Task BuildRom()")
end = s.index("    private static async Task WriteWithBackup(", start)

code = r'''    private sealed record RomProfile(string Name, string Script, string Asm, string Rom,
        string[] Tools, string[] GeneratedDirs);

    private static readonly string[] BasicTools = { "asl", "p2bin" };
    private static readonly string[] S3Dirs = { "Sound/PCM/generated", "Sound/DAC/generated" };

    private static readonly RomProfile Sonic1Profile = new("Sonic 1", "build.lua", "sonic",
        "s1built.bin", BasicTools, Array.Empty<string>());
    private static readonly RomProfile Sonic2Profile = new("Sonic 2", "build.lua", "s2",
        "s2built.bin", new[] { "asl", "p2bin", "saxman" },
        new[] { "sound/PCM/generated", "sound/DAC/generated", "sound/music/generated" });
    private static readonly RomProfile[] Sonic3Profiles =
    {
        new("Sonic 3 & Knuckles", "buildS3Complete.lua", "sonic3k", "sonic3k.bin", BasicTools, S3Dirs),
        new("Sonic 3", "buildS3.lua", "s3", "s3built.bin", BasicTools, S3Dirs),
        new("Sonic & Knuckles", "buildSK.lua", "sonic3k", "skbuilt.bin", BasicTools, S3Dirs)
    };

    private bool _buildingRom;

    private async Task BuildRom()
    {
        if (_buildingRom) return;
        if (_loadedProject is null)
        {
            await DisplayAlert("Compilar ROM", "Abra primeiro uma disassembly (Sonic 1, 2 ou 3&K).", "OK");
            return;
        }

        _buildingRom = true;
        string previousLabel = _fileLabel.Text;
        string title = "Compilar ROM";
        try
        {
            if (Unsaved) await SaveProjectChanges();
            if (Unsaved) return;

            var (root, asm) = FindDisassemblyRoot(_loadedProject.ConfigPath);
            RomProfile profile;
            if (asm == "sonic3k")
            {
                string[] names = Sonic3Profiles.Select(p => p.Name).ToArray();
                string? chosen = await DisplayActionSheet("Qual ROM compilar?", "Cancelar", null, names);
                int index = Array.IndexOf(names, chosen);
                if (index < 0) return;
                profile = Sonic3Profiles[index];
            }
            else profile = asm == "s2" ? Sonic2Profile : Sonic1Profile;
            title = "Compilar " + profile.Name;

            if (!File.Exists(Path.Combine(root, profile.Script)))
                throw new FileNotFoundException($"Falta {profile.Script} na disassembly.");

            string tools = Path.Combine(root, "build_tools", "Android-aarch64");
            foreach (string tool in profile.Tools)
            {
                string path = Path.Combine(tools, tool);
                if (!File.Exists(path))
                    throw new FileNotFoundException($"Falta build_tools/Android-aarch64/{tool} na disassembly.");
                if (!IsAndroidArm64Elf(path))
                    throw new InvalidDataException($"{tool} não é um executável ELF ARM64.");
            }

            string? nativeDir = Android.App.Application.Context.ApplicationInfo?.NativeLibraryDir;
            if (string.IsNullOrWhiteSpace(nativeDir))
                throw new InvalidOperationException("O Android não informou NativeLibraryDir.");
            string luaPath = Path.Combine(nativeDir, "liblua.so");
            if (!File.Exists(luaPath))
                throw new FileNotFoundException("Lua ARM64 (liblua.so) não está instalado no APK.", luaPath);
            if (!File.Exists("/system/bin/linker64"))
                throw new FileNotFoundException("Linker Android ARM64 ausente: /system/bin/linker64.");

            string romPath = Path.Combine(root, profile.Rom);
            bool confirm = await DisplayAlert(title,
                $"Saída: {profile.Rom}\nA compilação roda no telefone e pode demorar. Mantenha o app aberto.",
                "Compilar", "Cancelar");
            if (!confirm) return;

            // Pastas vazias podem se perder na importação; logs antigos confundem o resultado.
            foreach (string dir in profile.GeneratedDirs)
                Directory.CreateDirectory(Path.Combine(root, dir));
            File.Delete(Path.Combine(root, profile.Asm + ".log"));

            var wrapper = new List<string>
            {
                $"local root = {LuaString(root)}",
                "package.loaded[\"build_tools.lua.get_os_name\"] = { get_os_name = function() return \"Android\", \"aarch64\" end }",
                "local function shell_quote(value)",
                "    return \"'\" .. value:gsub(\"'\", \"'\\\\''\") .. \"'\"",
                "end",
                "local tools = {}"
            };
            foreach (string tool in profile.Tools)
                wrapper.Add($"tools[{LuaString("build_tools/Android-aarch64/" + tool)}] = \"/system/bin/linker64 \" .. shell_quote({LuaString(Path.Combine(tools, tool))})");
            wrapper.AddRange(new[]
            {
                "local original_execute = os.execute",
                "os.execute = function(command)",
                "    if type(command) ~= \"string\" then return original_execute(command) end",
                "    local used",
                "    for prefix, full in pairs(tools) do",
                "        if command:sub(1, #prefix) == prefix then",
                "            used = prefix",
                "            command = full .. command:sub(#prefix + 1)",
                "            break",
                "        end",
                "    end",
                "    print(\"[SonLVL] \" .. command)",
                "    local ok, how, code = original_execute(command)",
                "    if not ok and used and used:sub(-6) == \"saxman\" then error(\"saxman falhou ao comprimir a música\") end",
                "    return ok, how, code",
                "end",
                $"dofile(root .. {LuaString("/" + profile.Script)})"
            });
            string wrapperPath = Path.Combine(FileSystem.CacheDirectory, "sonlvl-android-wrapper.lua");
            await File.WriteAllTextAsync(wrapperPath, string.Join("\n", wrapper) + "\n",
                new System.Text.UTF8Encoding(false));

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
            startInfo.Environment["AS_MSGPATH"] = tools;

            // O build.lua renomeia a ROM antiga; só vale uma ROM gravada agora.
            DateTime? oldStamp = File.Exists(romPath) ? File.GetLastWriteTimeUtc(romPath) : null;

            _fileLabel.Text = $"Compilando {profile.Name}, aguarde…";
            DeviceDisplay.Current.KeepScreenOn = true;
            string log;
            int exitCode;
            try
            {
                using var process = new Process { StartInfo = startInfo };
                if (!process.Start()) throw new InvalidOperationException("Não foi possível iniciar Lua ARM64.");
                Task<string> stdoutTask = process.StandardOutput.ReadToEndAsync();
                Task<string> stderrTask = process.StandardError.ReadToEndAsync();
                await process.WaitForExitAsync();
                log = (await stdoutTask + "\n" + await stderrTask).Trim();
                exitCode = process.ExitCode;
            }
            finally { DeviceDisplay.Current.KeepScreenOn = false; }

            if (string.IsNullOrWhiteSpace(log)) log = "(O pipeline Lua não produziu saída.)";
            string logPath = Path.Combine(FileSystem.CacheDirectory, "sonlvl-build.log");
            await File.WriteAllTextAsync(logPath, log);
            string tail = log.Length > 4000 ? log[^4000..] : log;

            var rom = new FileInfo(romPath);
            bool fresh = rom.Exists && rom.Length > 0 && rom.LastWriteTimeUtc != oldStamp;
            // Com avisos do assembler o script sai com erro, mas a ROM está completa.
            bool warnings = exitCode != 0 && log.Contains("There were build warnings");

            if (!fresh || (exitCode != 0 && !warnings))
            {
                if (await DisplayAlert(title + " falhou", $"Código de saída: {exitCode}\n\n{tail}", "Enviar log", "Fechar"))
                    await Share.Default.RequestAsync(new ShareFileRequest { Title = "Log da compilação", File = new ShareFile(logPath) });
                return;
            }

            bool export = await DisplayAlert(warnings ? "ROM compilada com avisos" : "ROM compilada",
                $"{rom.Name}\n{rom.Length:N0} bytes" + (warnings ? "\n\n" + tail : ""), "Exportar", "Agora não");
            if (export)
                await Share.Default.RequestAsync(new ShareFileRequest { Title = "ROM " + profile.Name, File = new ShareFile(romPath) });
        }
        catch (Exception ex)
        {
            await DisplayAlert(title, ex.Message, "OK");
        }
        finally
        {
            _buildingRom = false;
            _fileLabel.Text = previousLabel;
        }
    }

    private static (string Root, string Asm) FindDisassemblyRoot(string configPath)
    {
        DirectoryInfo? dir = new DirectoryInfo(Path.GetDirectoryName(Path.GetFullPath(configPath))!);
        for (int depth = 0; depth < 10 && dir is not null; depth++, dir = dir.Parent)
        {
            foreach (string asm in new[] { "s2", "sonic3k", "sonic" })
                if (File.Exists(Path.Combine(dir.FullName, asm + ".asm"))
                    && Directory.Exists(Path.Combine(dir.FullName, "build_tools")))
                    return (dir.FullName, asm);
        }
        throw new DirectoryNotFoundException(
            "Raiz da disassembly não encontrada. Importe a pasta que contém s2.asm, sonic3k.asm ou sonic.asm e build_tools.");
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
s = s[:start] + code + s[end:]

# Textos da interface que ainda diziam "no PC".
s = s.replace('"Compilar no PC|Compilar no PC|Build on PC|Compilar en PC"',
              '"Compilar no telefone|Compilar no telemóvel|Build on phone|Compilar en el móvil"')
for old, new in (("Compilar no PC envia o ZIP.", "Compilar gera a ROM no telefone."),
                 ("Build on PC shares the ZIP.", "Build on phone creates the ROM."),
                 ("Compilar en PC comparte el ZIP.", "Compilar genera la ROM en el móvil.")):
    s = s.replace(old, new)

main.write_text(s, encoding="utf-8")
print("Compilação de Sonic 1, 2 e 3&K (ARM64) integrada.")
