#!/usr/bin/env python3
# Abas fora da rolagem: a aba "Fase" não pode sumir. Rodar por último.
from pathlib import Path
main = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent / 'MainPage.cs'
s = main.read_text(encoding='utf-8-sig')

def rep(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit('trecho nao encontrado: ' + old)
    s = s.replace(old, new)

rep('    private void SetupTabs(HorizontalStackLayout bar)',
    '    private readonly HorizontalStackLayout _tabBar = new() { Spacing = 6, Padding = new Thickness(8, 1, 0, 1) };\n\n'
    '    private void SetupTabs(HorizontalStackLayout bar)')
rep('bar.Insert(at++, button);', '_tabBar.Add(button);')
rep('        int at = 0;\n', '')
# ao trocar de aba, a lista de botões volta para o começo
rep('            foreach (var (view, tab) in map) view.IsVisible = tab == name;\n',
    '            foreach (var (view, tab) in map) view.IsVisible = tab == name;\n'
    '            if (bar.Parent is ScrollView scroll) _ = scroll.ScrollToAsync(0, 0, false);\n')
rep('        edRoot.Add(new ScrollView { Orientation = ScrollOrientation.Horizontal, Content = modes }, 0, 1);',
    '        var menuRow = new Grid { ColumnDefinitions = { new ColumnDefinition(GridLength.Auto), new ColumnDefinition(GridLength.Star) } };\n'
    '        menuRow.Add(_tabBar, 0, 0);\n'
    '        menuRow.Add(new ScrollView { Orientation = ScrollOrientation.Horizontal, Content = modes }, 1, 0);\n'
    '        edRoot.Add(menuRow, 0, 1);')
main.write_text(s, encoding='utf-8')
print('ok')
