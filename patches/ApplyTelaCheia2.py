#!/usr/bin/env python3
# Tela cheia de verdade: usa a área do recorte da câmera e esconde as barras. Rodar por último.
from pathlib import Path
root = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent

# Tema próprio: recorte de tela + barras transparentes
styles = root / 'Platforms/Android/Resources/values/styles.xml'
styles.parent.mkdir(parents=True, exist_ok=True)
styles.write_text("""<?xml version="1.0" encoding="utf-8"?>
<resources>
  <style name="SonLvl.Fullscreen" parent="Maui.SplashTheme">
    <item name="android:windowLayoutInDisplayCutoutMode">shortEdges</item>
    <item name="android:windowDrawsSystemBarBackgrounds">true</item>
    <item name="android:statusBarColor">@android:color/transparent</item>
    <item name="android:navigationBarColor">@android:color/transparent</item>
    <item name="android:windowFullscreen">true</item>
  </style>
</resources>
""", encoding='utf-8')

act = root / 'Platforms/Android/MainActivity.cs'
t = act.read_text(encoding='utf-8-sig')
if t.count('@style/Maui.SplashTheme') != 1:
    raise SystemExit('tema nao encontrado')
t = t.replace('@style/Maui.SplashTheme', '@style/SonLvl.Fullscreen')

# esconde as barras de novo ao abrir, ao voltar e ao mexer na janela
hide = """
    private void EnterFullscreen()
    {
        if (Window is null) return;
        AndroidX.Core.View.WindowCompat.SetDecorFitsSystemWindows(Window, false);
        var bars = AndroidX.Core.View.WindowCompat.GetInsetsController(Window, Window.DecorView);
        if (bars is null) return;
        bars.SystemBarsBehavior = AndroidX.Core.View.WindowInsetsControllerCompat.BehaviorShowTransientBarsBySwipe;
        bars.Hide(AndroidX.Core.View.WindowInsetsCompat.Type.SystemBars());
    }

    protected override void OnResume() { base.OnResume(); EnterFullscreen(); }
    protected override void OnPostCreate(Android.OS.Bundle? savedInstanceState)
    {
        base.OnPostCreate(savedInstanceState);
        EnterFullscreen();
        Window?.DecorView.SetOnSystemUiVisibilityChangeListener(new FullscreenListener(this));
    }

    private sealed class FullscreenListener : Java.Lang.Object, Android.Views.View.IOnSystemUiVisibilityChangeListener
    {
        private readonly MainActivity _activity;
        public FullscreenListener(MainActivity activity) { _activity = activity; }
        public void OnSystemUiVisibilityChange(Android.Views.StatusBarVisibility visibility)
        {
            _activity.Window?.DecorView.PostDelayed(() => _activity.EnterFullscreen(), 1500);
        }
    }
"""
i = t.rindex('}')
t = t[:i] + hide + '}\n'
act.write_text(t, encoding='utf-8')

# a página ocupa a tela toda, sem margem de área segura
main = root / 'MainPage.cs'
s = main.read_text(encoding='utf-8-sig')
old = '        Content = edRoot;'
if s.count(old) != 1:
    raise SystemExit('Content nao encontrado')
s = s.replace(old, '        SafeAreaEdges = SafeAreaEdges.None;\n        Content = edRoot;')
main.write_text(s, encoding='utf-8')
print('ok')
