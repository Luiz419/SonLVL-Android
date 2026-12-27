#!/usr/bin/env python3
# Mover o Sonic (S1/S2/S3K) e mover/adicionar/apagar anéis (S2/S3K).
from pathlib import Path
main = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent / 'MainPage.cs'
s = main.read_text(encoding='utf-8-sig')

def rep(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit('trecho nao encontrado: ' + old)
    s = s.replace(old, new)

# só o início da fase (os outros são das demos dos créditos)
rep('"startpositions", StringComparison.OrdinalIgnoreCase)))', '"startpositions", StringComparison.OrdinalIgnoreCase)).Take(1))')

rep('RingArt.Load(project.ConfigPath);', 'RingArt.Load(project.ConfigPath);\n        _markerLevel = level; _held = null;')
rep('modes.Add(MakeButton("Balde", ToggleLayoutFill));',
    'modes.Add(MakeButton("Balde", ToggleLayoutFill));\n        modes.Add(MakeButton("Ferramentas de objetos", CycleMarkerTool));')
rep('if (_placingObject && _workspace.Mode == EditorMode.Objects)',
    '''if (_markerTool > 0 && _workspace.Mode == EditorMode.Objects)
            {
                _ = EditMarkerAsync((int)Math.Round(worldX), (int)Math.Round(worldY));
                return;
            }
            if (_placingObject && _workspace.Mode == EditorMode.Objects)''')
rep('    private void PaintLayoutAt(', '''    private SonLvlLevel? _markerLevel;
    private int _markerTool;
    private (bool Start, int Index)? _held;

    private Task CycleMarkerTool()
    {
        _markerTool = (_markerTool + 1) % 4; _held = null;
        _workspace.SetMode(EditorMode.Objects);
        _workspace.ClearObjectSelection();
        _modeLabel.Text = _markerTool switch
        {
            1 => "Mover: toque no Sonic ou num anel e depois no destino",
            2 => "Adicionar anel: toque no lugar",
            3 => "Apagar anel: toque no anel",
            _ => "Modo: Objetos"
        };
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

    private async Task EditMarkerAsync(int x, int y)
    {
        var rings = (List<LevelMarker>)_workspace.Rings;
        var starts = (List<LevelMarker>)_workspace.StartPositions;
        var point = new LevelMarker(Math.Clamp(x, 0, 0xFFFE), Math.Clamp(y, 0, 0x0FFF));
        int Find(List<LevelMarker> list, int range) => list.FindIndex(m =>
            (m.X != 0 || m.Y != 0) && Math.Abs(m.X - x) <= range && Math.Abs(m.Y - y) <= range);
        bool s1 = _workspace.ObjectLayoutFormat == "S1";
        bool start;
        if (_markerTool == 1)
        {
            if (_held is null)
            {
                int i = Find(starts, 24);
                if (i >= 0) _held = (true, i);
                else if ((i = Find(rings, 12)) >= 0) _held = (false, i);
                _modeLabel.Text = _held is null ? "Nada aqui. Toque no Sonic ou num anel." : "Agora toque no destino.";
                return;
            }
            start = _held.Value.Start;
            (start ? starts : rings)[_held.Value.Index] = point;
            _held = null;
        }
        else
        {
            if (s1) { _modeLabel.Text = "No Sonic 1 os anéis são objetos."; return; }
            start = false;
            if (_markerTool == 2) rings.Add(point);
            else
            {
                int i = Find(rings, 12);
                if (i < 0) return;
                rings.RemoveAt(i);
            }
        }
        _canvas.Invalidate();
        try
        {
            var assets = _markerLevel!.Assets.Where(a => start
                ? a.Key.StartsWith("startpos", StringComparison.OrdinalIgnoreCase)
                : a.Key.Equals("rings", StringComparison.OrdinalIgnoreCase)).ToArray();
            if (assets.Length == 0 || (!start && assets.Length != 1))
                throw new InvalidOperationException("Arquivo não identificado; nada foi gravado.");
            var order = _workspace.ObjectLayoutByteOrder;
            byte[] Words(params int[] v) => v.SelectMany(w => order == ByteOrder.BigEndian
                ? new[] { (byte)(w >> 8), (byte)w } : new[] { (byte)w, (byte)(w >> 8) }).ToArray();
            var asset = assets[0];
            byte[] data;
            if (start)
            {
                data = await File.ReadAllBytesAsync(asset.Path);
                int offset = 0, at = asset.ConfigValue.LastIndexOf(":0x", StringComparison.OrdinalIgnoreCase);
                if (at >= 0) offset = Convert.ToInt32(asset.ConfigValue[(at + 3)..].Trim(), 16);
                Words(point.X, point.Y).CopyTo(data, offset);
            }
            else if (_workspace.ObjectLayoutFormat == "S2")
                data = Sonic2RingCodec.WriteGroups(rings.OrderBy(m => m.X)
                    .Select(m => new Sonic2RingGroup(m.X, m.Y, 1, false)), true, order);
            else
                data = rings.OrderBy(m => m.X).SelectMany(m => Words(m.X, m.Y))
                    .Concat(Words(0xFFFF, 0xFFFF)).ToArray();
            await WriteWithBackup(asset.Path, data);
            _modeLabel.Text = $"Salvo: X {point.X:X4}, Y {point.Y:X4}";
        }
        catch (Exception ex) { _modeLabel.Text = "Falha ao salvar: " + ex.Message; }
    }

    private void PaintLayoutAt(''')
main.write_text(s, encoding='utf-8')
print('ok')
