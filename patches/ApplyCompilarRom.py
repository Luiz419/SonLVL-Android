# Compila a ROM no próprio celular (arm64). Rodar por último.
from pathlib import Path
import os, subprocess, glob, tarfile, urllib.request
root = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent
main = root / 'MainPage.cs'
s = main.read_text(encoding='utf-8-sig')
a = s.index('    private async Task BuildRom()'); b = s.index('    private static async Task WriteWithBackup(')
s = s[:a] + r'''    private async Task BuildRom()
    {
        if (ProjectRoot is not string source) return;
        try
        {
            if (Unsaved) await SaveProjectChanges();
            if (Unsaved) return;
            var scripts = Directory.GetFiles(source, "build*.lua").Select(Path.GetFileName).ToArray();
            if (scripts.Length == 0) throw new FileNotFoundException("Não há build.lua na pasta. Abra a pasta inteira da decompilação.");
            string? script = await DisplayActionSheet("Script de compilação", "X", null, scripts!);
            if (!scripts.Contains(script)) return;
            _modeLabel.Text = "Compilando a ROM, aguarde…";
            var (log, rom) = await Task.Run(() => RunBuild(source, script!));
            if (rom is null) { await DisplayAlert("A compilação falhou", log.Length > 2500 ? log[^2500..] : log, "OK"); return; }
            await Share.Default.RequestAsync(new ShareFileRequest("ROM", new ShareFile(rom)));
        }
        catch (Exception ex) { await DisplayAlert("Compilar ROM", ex.Message, "OK"); }
    }

    private static async Task<(string, string?)> RunBuild(string source, string script)
    {
        // compila numa cópia, para não encher o projeto de arquivos temporários
        string work = Path.Combine(FileSystem.CacheDirectory, "build");
        if (Directory.Exists(work)) Directory.Delete(work, true);
        foreach (string f in Directory.EnumerateFiles(source, "*", SearchOption.AllDirectories))
        {
            string to = Path.Combine(work, Path.GetRelativePath(source, f));
            Directory.CreateDirectory(Path.GetDirectoryName(to)!);
            File.Copy(f, to);
        }
        // Normaliza executáveis ARM64 no cache de build, sem modificar a pasta original.
        string buildTools = Path.Combine(work, "build_tools");
        if (!Directory.Exists(buildTools))
            throw new DirectoryNotFoundException("A pasta build_tools não existe na raiz da decompilação aberta. Abra a pasta raiz completa (a que contém build.lua e build_tools).");

        string androidTools = Path.Combine(buildTools, "Android-aarch64");
        string linuxTools = Path.Combine(buildTools, "Linux-aarch64");
        if (Directory.Exists(androidTools))
        {
            Directory.CreateDirectory(linuxTools);
            foreach (string f in Directory.GetFiles(androidTools))
            {
                string to = Path.Combine(linuxTools, Path.GetFileName(f));
                File.Copy(f, to, true);
                Android.Systems.Os.Chmod(to, 448);
            }
        }

        // s1disasm exige build_tools/toybox-aarch64/p2bin. Procura p2bin
        // existente nas subpastas e o coloca no caminho solicitado pelo script.
        string toyboxTools = Path.Combine(buildTools, "toybox-aarch64");
        Directory.CreateDirectory(toyboxTools);
        string? p2bin = Directory.GetFiles(buildTools, "p2bin", SearchOption.AllDirectories)
            .FirstOrDefault(f => !Path.GetFullPath(f).Equals(Path.GetFullPath(Path.Combine(toyboxTools, "p2bin")), StringComparison.Ordinal));
        if (p2bin is not null)
        {
            string targetP2bin = Path.Combine(toyboxTools, "p2bin");
            File.Copy(p2bin, targetP2bin, true);
            Android.Systems.Os.Chmod(targetP2bin, 448);
        }
        else
        {
            throw new FileNotFoundException("O script da Decomp exige build_tools/toybox-aarch64/p2bin, mas não encontrei p2bin em build_tools. O executável ARM64 compatível precisa estar incluído ou ser recompilado; não é seguro usar binário de outra arquitetura.");
        }
        string lua = Path.Combine(FileSystem.AppDataDirectory, "lua");
        using (var input = await FileSystem.OpenAppPackageFileAsync("lua.bin"))
        using (var output = File.Create(lua)) await input.CopyToAsync(output);
        Android.Systems.Os.Chmod(lua, 448);
        var info = new System.Diagnostics.ProcessStartInfo(lua, script)
        { WorkingDirectory = work, RedirectStandardOutput = true, RedirectStandardError = true, RedirectStandardInput = true, UseShellExecute = false };
        DateTime start = DateTime.UtcNow.AddSeconds(-2);
        using var p = System.Diagnostics.Process.Start(info)!;
        p.StandardInput.Close();
        var outText = p.StandardOutput.ReadToEndAsync();
        var errText = p.StandardError.ReadToEndAsync();
        using var limit = new CancellationTokenSource(TimeSpan.FromMinutes(10));
        try { await p.WaitForExitAsync(limit.Token); }
        catch (OperationCanceledException) { p.Kill(true); throw new TimeoutException("A compilação passou de 10 minutos."); }
        string log = await outText + await errText;
        foreach (string f in Directory.GetFiles(work, "*.log")) log += "\n" + File.ReadAllText(f);
        string? rom = Directory.GetFiles(work, "*.bin").FirstOrDefault(f => File.GetLastWriteTimeUtc(f) >= start && new FileInfo(f).Length > 100000);
        return (log, rom);
    }

''' + s[b:]
main.write_text(s.replace('MakeButton("Compilar no PC", BuildRom)', 'MakeButton("Compilar ROM", BuildRom)'), encoding='utf-8')

# targetSdk 28: o Android só deixa o app executar o montador assim
(root / 'Platforms/Android/AndroidManifest.xml').write_text('<?xml version="1.0" encoding="utf-8"?>\n<manifest xmlns:android="http://schemas.android.com/apk/res/android">\n  <uses-sdk android:targetSdkVersion="28" />\n  <application />\n</manifest>\n')
raw = root / 'Resources/Raw'; raw.mkdir(parents=True, exist_ok=True)
urllib.request.urlretrieve('https://www.lua.org/ftp/lua-5.4.7.tar.gz', '/tmp/lua.tgz')
tarfile.open('/tmp/lua.tgz').extractall('/tmp')
ndk = os.environ.get('ANDROID_NDK_LATEST_HOME') or os.environ['ANDROID_NDK_HOME']
src = [f for f in glob.glob('/tmp/lua-5.4.7/src/*.c') if not f.endswith('luac.c')]
subprocess.check_call([ndk + '/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android26-clang', '-O2', '-DLUA_USE_POSIX', '-o', str(raw / 'lua.bin'), *src, '-lm'])
proj = root / 'SonLVL.Mobile.csproj'
t = proj.read_text(encoding='utf-8-sig')
if 'MauiAsset' not in t:
    t = t.replace('</Project>', '  <ItemGroup>\n    <MauiAsset Include="Resources\\Raw\\**" LogicalName="%(RecursiveDir)%(Filename)%(Extension)" />\n  </ItemGroup>\n</Project>')
    proj.write_text(t, encoding='utf-8')
