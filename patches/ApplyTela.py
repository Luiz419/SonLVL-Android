#!/usr/bin/env python3
# HUD menor, rodapé compacto e tela cheia sem faixa preta. Rodar por último.
from pathlib import Path
root = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent

def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding='utf-8-sig')
    for old, new in pairs:
        if s.count(old) != 1:
            # O MainPage do v2.7.0 já usa toolbar agrupada; o antigo ajuste
            # de spacing não se aplica nesse formato. O espaçamento já está compacto.
            if rel == 'MainPage.cs' and old == 'Spacing = 8, Padding = new Thickness(12, 6) };' and s.count('var modes = new VerticalStackLayout { Spacing = 3, Padding = new Thickness(8, 5) };') == 1:
                continue
            raise SystemExit(f'{rel}: trecho nao encontrado: {old}')
        s = s.replace(old, new)
    p.write_text(s, encoding='utf-8')

edit('Editor/PixelCanvasDrawable.cs', [
    ('DrawHud(canvas, left, top);', 'canvas.SaveState(); canvas.Scale(0.45f, 0.45f); DrawHud(canvas, left, top); canvas.RestoreState();')])
edit('MainPage.cs', [
    ('var footer = new VerticalStackLayout', 'var footer = new HorizontalStackLayout'),
    ('Children = { _modeLabel, _fileLabel, zoomControls,\n                new Label { Text = "Gestos: arrastar = mover • pinça = zoom", TextColor = Color.FromArgb("#8291A5"), FontSize = 11 } }',
     'Children = { zoomControls, _modeLabel, _fileLabel }'),
    ('Padding = new Thickness(14, 8),\n            Spacing = 5,', 'Padding = new Thickness(10, 2),\n            Spacing = 12,'),
    ('Padding = new Thickness(14, 10),', 'Padding = new Thickness(10, 2),'),
    ('Spacing = 8, Padding = new Thickness(12, 6) };', 'Spacing = 6, Padding = new Thickness(8, 1) };')])
edit('Platforms/Android/MainActivity.cs', [
    ('        AndroidX.Core.View.WindowCompat.SetDecorFitsSystemWindows(Window, false);',
     '''        if (OperatingSystem.IsAndroidVersionAtLeast(28) && Window.Attributes is { } attrs)
        {
            attrs.LayoutInDisplayCutoutMode = Android.Views.LayoutInDisplayCutoutMode.ShortEdges;
            Window.Attributes = attrs;
        }
        AndroidX.Core.View.WindowCompat.SetDecorFitsSystemWindows(Window, false);''')])
print('ok')
