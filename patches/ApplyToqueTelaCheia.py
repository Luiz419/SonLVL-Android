#!/usr/bin/env python3
# Um toque coloca o chunk (arrastar só move a tela) e tela cheia.
from pathlib import Path
import re
root = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent
main = root / 'MainPage.cs'
s = main.read_text(encoding='utf-8-sig')

def rep(old, new, count=1):
    global s
    if s.count(old) != count:
        raise SystemExit(f'trecho nao encontrado ({s.count(old)}x): {old}')
    s = s.replace(old, new)

# arrastar não pinta mais
a = s.index('_paintingLayout = true;\n')
b = s.index('PaintLayoutAt(touch.X, touch.Y);', a) + len('PaintLayoutAt(touch.X, touch.Y);')
s = s[:a] + 'return;' + s[b:]

# toque coloca / apaga / preenche e mostra a coordenada
rep('if (_workspace.Layout is not null && _workspace.Mode is (EditorMode.Foreground or EditorMode.Background)) return;',
    '''if (_workspace.Layout is not null && _workspace.Mode is (EditorMode.Foreground or EditorMode.Background))
            {
                var plane = _workspace.Mode == EditorMode.Background ? _workspace.Layout.Background : _workspace.Layout.Foreground;
                int col = (int)Math.Floor((point.Value.X - _workspace.PanX) / _workspace.Zoom / 24d);
                int row = (int)Math.Floor((point.Value.Y - _workspace.PanY) / _workspace.Zoom / 24d);
                if (col < 0 || row < 0 || col >= plane.GetLength(0) || row >= plane.GetLength(1)) return;
                _workspace.BeginLayoutEdit();
                _lastPaintCellX = _lastPaintCellY = int.MinValue;
                PaintLayoutAt((float)point.Value.X, (float)point.Value.Y);
                _workspace.EndLayoutEdit();
                int size = _workspace.LayoutFormat == LayoutGameFormat.Sonic1Separate ? 256 : 128;
                _modeLabel.Text = $"Coluna {col:X2}, linha {row:X2} (X {col * size:X4}, Y {row * size:X4}): chunk {plane[col, row]:X2}";
                _ = RefreshLayoutPreviewAsync();
                return;
            }''')

# escolher chunk ou ferramenta entra no modo de layout
old = '_modeLabel.Text = $"Pincel selecionado: chunk {chunkIndex:X2}";'
rep(old, 'EnterLayoutMode(); ' + old, s.count(old))
rep('_modeLabel.Text = _workspace.LayoutEraseMode ?', 'EnterLayoutMode();\n        _modeLabel.Text = _workspace.LayoutEraseMode ?')
rep('    private void PaintLayoutAt(', '''    private void EnterLayoutMode()
    {
        if (_workspace.Layout is null || _workspace.Mode is (EditorMode.Foreground or EditorMode.Background)) return;
        _workspace.SetMode(EditorMode.Foreground);
        _canvas.Invalidate();
    }

    private void PaintLayoutAt(''')
main.write_text(s, encoding='utf-8')

# tela cheia (barras voltam ao deslizar da borda)
act = root / 'Platforms/Android/MainActivity.cs'
t = act.read_text(encoding='utf-8-sig')
i = t.rindex('}')
t = t[:i] + '''
    public override void OnWindowFocusChanged(bool hasFocus)
    {
        base.OnWindowFocusChanged(hasFocus);
        if (!hasFocus || Window is null) return;
        AndroidX.Core.View.WindowCompat.SetDecorFitsSystemWindows(Window, false);
        var bars = AndroidX.Core.View.WindowCompat.GetInsetsController(Window, Window.DecorView);
        if (bars is null) return;
        bars.SystemBarsBehavior = AndroidX.Core.View.WindowInsetsControllerCompat.BehaviorShowTransientBarsBySwipe;
        bars.Hide(AndroidX.Core.View.WindowInsetsCompat.Type.SystemBars());
    }
}
'''
act.write_text(t, encoding='utf-8')
print('ok')
