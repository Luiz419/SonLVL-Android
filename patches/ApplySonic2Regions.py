from pathlib import Path

# O ZIP pode conter uma pasta-raiz com nome/versionamento diferente.
# Localiza o projeto pela estrutura real, sem depender do nome do diretório.
source = Path("source")
candidates = []
for core_dir in source.rglob("SonLVL.Core"):
    root = core_dir.parent
    required = (
        root / "SonLVL.Mobile" / "MainPage.cs",
        root / "SonLVL.Mobile" / "Editor",
        root / "SonLVL.Core.Tests" / "Program.cs",
        core_dir / "Formats",
    )
    if all(path.exists() for path in required):
        candidates.append(root)

if len(candidates) != 1:
    print("Raízes candidatas encontradas:")
    for candidate in candidates:
        print(" -", candidate)
    print("Estrutura observada em source/:")
    for path in sorted(source.rglob("*.csproj")):
        print(" -", path)
    raise SystemExit(
        f"Esperava exatamente uma raiz SonLVL Android compatível; encontrei {len(candidates)}."
    )

r = candidates[0]
print("Projeto SonLVL localizado:", r)
core=r/"SonLVL.Core/Formats"; ed=r/"SonLVL.Mobile/Editor"; main=r/"SonLVL.Mobile/MainPage.cs"

(core/"LevelSceneRegionCache.cs").write_text(r'''namespace SonLVL.Core.Formats;
public sealed class LevelSceneRegionCache
{
    readonly byte[,] tiles; readonly IReadOnlyList<BlockPattern> blocks;
    readonly IReadOnlyList<ChunkBlockEntry[]> chunks; readonly Action invalidate;
    readonly int capacity; readonly object gate=new();
    readonly Dictionary<int,LinkedListNode<(int Id,byte[,] Pixels)>> cache=new();
    readonly LinkedList<(int Id,byte[,] Pixels)> lru=new();
    readonly HashSet<int> pending=new(); readonly SemaphoreSlim workers=new(2,2);
    public LevelSceneRegionCache(LayoutDocument layout,byte[,] tiles,IReadOnlyList<BlockPattern> blocks,
        IReadOnlyList<ChunkBlockEntry[]> chunks,Action invalidate,int capacity=48)
    { ArgumentNullException.ThrowIfNull(layout); this.tiles=tiles; this.blocks=blocks; this.chunks=chunks;
      this.invalidate=invalidate; this.capacity=Math.Clamp(capacity,8,256); }
    public int ChunkPixelSize => chunks.Count > 0 && chunks[0].Length == 256 ? 256 : 128;
    public bool TryGetChunk(int id,out byte[,]? pixels)
    {
        pixels=null; if((uint)id>=(uint)chunks.Count)return false;
        lock(gate){if(cache.TryGetValue(id,out var n)){lru.Remove(n);lru.AddFirst(n);pixels=n.Value.Pixels;return true;}
            if(!pending.Add(id))return false;}
        _=ComposeAsync(id); return false;
    }
    async Task ComposeAsync(int id)
    {
        try {
            await workers.WaitAsync().ConfigureAwait(false); byte[,] result;
            try { result=await Task.Run(()=>LevelSceneComposer.ComposeChunk(id,tiles,blocks,chunks)).ConfigureAwait(false); }
            finally { workers.Release(); }
            lock(gate){pending.Remove(id);var n=lru.AddFirst((id,result));cache[id]=n;
                while(cache.Count>capacity){var last=lru.Last!;cache.Remove(last.Value.Id);lru.RemoveLast();}}
            invalidate();
        } catch { lock(gate)pending.Remove(id); invalidate(); }
    }
    public void Clear(){lock(gate){cache.Clear();lru.Clear();pending.Clear();}}
}
''',encoding="utf-8")

p=core/"LevelSceneComposer.cs"; s=p.read_text()
if "ComposeChunk(" not in s:
 s=s.replace("    private static byte[,] ComposePlane",r'''
    public static byte[,] ComposeChunk(int id,byte[,] pixels,IReadOnlyList<BlockPattern> blocks,IReadOnlyList<ChunkBlockEntry[]> chunks)
    {
        if((uint)id>=(uint)chunks.Count)return new byte[128,128];
        var chunk=chunks[id]; int side=chunk.Length==256?16:chunk.Length==64?8:throw new InvalidDataException("Dimensão de chunk não suportada.");
        var o=new byte[side*16,side*16];
        int cols=pixels.GetLength(0)/8, count=cols*(pixels.GetLength(1)/8); if(cols==0)return o;
        for(int by=0;by<side;by++)for(int bx=0;bx<side;bx++){
            var e=chunk[by*side+bx]; if(e.Block>=blocks.Count)continue; var b=blocks[e.Block];
            for(int ty=0;ty<2;ty++)for(int tx=0;tx<2;tx++){
                var a=b.Get(e.XFlip?1-tx:tx,e.YFlip?1-ty:ty);
                var t=a with{XFlip=a.XFlip^e.XFlip,YFlip=a.YFlip^e.YFlip}; if(t.Tile>=count)continue;
                int sx0=(t.Tile%cols)*8,sy0=(t.Tile/cols)*8,dx=bx*16+tx*8,dy=by*16+ty*8;
                for(int y=0;y<8;y++)for(int x=0;x<8;x++)
                    o[dx+x,dy+y]=(byte)(t.Palette*16+(pixels[sx0+(t.XFlip?7-x:x),sy0+(t.YFlip?7-y:y)]&15));
            }
        } return o;
    }

    private static byte[,] ComposePlane''',1)
 p.write_text(s)

p=core/"ObjectLayoutCodec.cs"; s=p.read_text()
s=s.replace("bool XFlip, bool YFlip, bool LoadAtAnyY)","bool XFlip, bool YFlip, bool LoadAtAnyY, bool LongDistance = false, bool RememberState = false)",1)
if "bool LongDistance" not in s:
    s=s.replace("bool LoadAtAnyY, bool RememberState = false)","bool LoadAtAnyY, bool LongDistance = false, bool RememberState = false)",1)
if "ReadSonic2(" not in s:
 pos=s.index("    public static byte[] WriteSonic3K(")
 s=s[:pos]+r'''
    public static IReadOnlyList<LevelObject> ReadSonic2(byte[] data,ByteOrder order=ByteOrder.BigEndian)
    {
        if(data.Length%6!=0)throw new InvalidDataException("Arquivo de objetos S2 inválido (múltiplo de 6).");
        var list=new List<LevelObject>();
        for(int p=0;p<data.Length;p+=6){ushort x=ReadU16(data,p,order);if(x==0xFFFF)break;
            ushort f=ReadU16(data,p+2,order);
            list.Add(new LevelObject(x,f&0xFFF,data[p+4],data[p+5],(f&0x2000)!=0,(f&0x4000)!=0,false,(f&0x1000)!=0,(f&0x8000)!=0));
            if(list.Count>100000)throw new InvalidDataException("Objetos demais.");}
        return list;
    }
    public static byte[] WriteSonic2(IReadOnlyList<LevelObject> objects,bool terminator=true,ByteOrder order=ByteOrder.BigEndian)
    {
        var data=new byte[(objects.Count+(terminator?1:0))*6];int p=0;
        foreach(var o in objects){WriteU16(data,p,(ushort)Math.Clamp(o.X,0,65535),order);
            ushort f=(ushort)(Math.Clamp(o.Y,0,4095)|(o.LongDistance?0x1000:0)|(o.XFlip?0x2000:0)|(o.YFlip?0x4000:0)|(o.RememberState?0x8000:0));
            WriteU16(data,p+2,f,order);data[p+4]=o.Id;data[p+5]=o.SubType;p+=6;}
        if(terminator)WriteU16(data,p,0xFFFF,order);return data;
    }

''' + s[pos:]
p.write_text(s)

(core/"Sonic2RingCodec.cs").write_text(r'''namespace SonLVL.Core.Formats;
public readonly record struct Sonic2RingGroup(int X,int Y,byte Count,bool Vertical);
public static class Sonic2RingCodec
{
 public static IReadOnlyList<Sonic2RingGroup> ReadGroups(byte[] d,ByteOrder o=ByteOrder.BigEndian)
 {
  if(d.Length<2)throw new InvalidDataException("Arquivo de anéis S2 truncado.");
  ushort U(int p)=>o==ByteOrder.BigEndian?(ushort)(d[p]<<8|d[p+1]):(ushort)(d[p]|d[p+1]<<8);
  var a=new List<Sonic2RingGroup>();
  for(int p=0;p+1<d.Length;)
  {
   int x=U(p);
   if(x==0xFFFF)return a; // Sonic 2 usa terminador de 2 bytes FF FF, não uma palavra extra de 4 bytes.
   if(p+3>=d.Length)throw new InvalidDataException("Registro de anel S2 incompleto antes do terminador.");
   int f=U(p+2);
   a.Add(new(x,f&4095,(byte)(((f>>12)&7)+1),(f&0x8000)!=0));
   p+=4;
  }
  throw new InvalidDataException("Terminador FF FF ausente no arquivo de anéis S2.");
 }
 public static IReadOnlyList<LevelMarker> ExpandMarkers(IEnumerable<Sonic2RingGroup> groups,int spacing=24)
 {var a=new List<LevelMarker>();foreach(var g in groups)for(int i=0;i<g.Count;i++)a.Add(new(g.X+(g.Vertical?0:i*spacing),g.Y+(g.Vertical?i*spacing:0)));return a;}
 public static byte[] WriteGroups(IEnumerable<Sonic2RingGroup> groups,bool terminator=true,ByteOrder o=ByteOrder.BigEndian)
 {
  var list=groups.ToArray();var d=new byte[list.Length*4+(terminator?2:0)];int p=0;
  void W(int q,ushort v){if(o==ByteOrder.BigEndian){d[q]=(byte)(v>>8);d[q+1]=(byte)v;}else{d[q]=(byte)v;d[q+1]=(byte)(v>>8);}}
  foreach(var g in list){if(g.Count<1||g.Count>8||g.X<0||g.X>=65535||g.Y<0||g.Y>4095)throw new InvalidDataException("Grupo S2 inválido.");
   W(p,(ushort)g.X);W(p+2,(ushort)(g.Y|((g.Count-1)<<12)|(g.Vertical?0x8000:0)));p+=4;}
  if(terminator)W(p,0xFFFF);return d;
 }
}
''',encoding="utf-8")

p=ed/"EditorWorkspace.cs"; s=p.read_text()
s=s.replace('    public string ObjectLayoutCompression { get; private set; } = "Uncompressed";','    public string ObjectLayoutCompression { get; private set; } = "Uncompressed";\n    public string ObjectLayoutFormat { get; private set; } = "S3K";\n    public LevelSceneRegionCache? RegionCache { get; private set; }',1)
s=s.replace('        ObjectLayoutCompression = "Uncompressed";','        ObjectLayoutCompression = "Uncompressed"; ObjectLayoutFormat = "S3K"; RegionCache?.Clear(); RegionCache = null;',1)
s=s.replace('    public void SetObjectSaveTarget(string? path, ByteOrder byteOrder, string compression)\n    { ObjectLayoutSavePath = path; ObjectLayoutByteOrder = byteOrder; ObjectLayoutCompression = compression; }','    public void SetObjectSaveTarget(string? path, ByteOrder byteOrder, string compression, string format = "S3K")\n    { ObjectLayoutSavePath = path; ObjectLayoutByteOrder = byteOrder; ObjectLayoutCompression = compression; ObjectLayoutFormat = format; }\n    public void SetRegionCache(LevelSceneRegionCache? cache) { RegionCache?.Clear(); RegionCache=cache; ScenePixels=null; BackgroundScenePixels=null; }',1)
ix=s.index("    public void SetImportedFile(")
s=s[:ix]+s[ix:].replace("        ArtPixels = null; ScenePixels = null; BackgroundScenePixels = null;",
    "        ArtPixels = null; ScenePixels = null; BackgroundScenePixels = null; RegionCache?.Clear(); RegionCache=null;",1)
p.write_text(s)

p=ed/"PixelCanvasDrawable.cs"; s=p.read_text()
needle="        if (workspace.Mode == EditorMode.Art && workspace.ArtPixels is { } art)"
if "workspace.RegionCache is { } regionCache" not in s:
 s=s.replace(needle,r'''        if(workspace.RegionCache is { } regionCache && workspace.Layout is { } regionLayout &&
           workspace.Mode is (EditorMode.Level or EditorMode.Foreground or EditorMode.Background or EditorMode.Objects))
        {
            if(workspace.Mode==EditorMode.Level) DrawRegionPlane(canvas,regionCache,regionLayout.Background,workspace.ArtPalette,left,top,right,bottom,zoom,false);
            if(workspace.Mode is EditorMode.Level or EditorMode.Foreground or EditorMode.Objects)
                DrawRegionPlane(canvas,regionCache,regionLayout.Foreground,workspace.ArtPalette,left,top,right,bottom,zoom,workspace.Mode==EditorMode.Level);
            if(workspace.Mode==EditorMode.Foreground)DrawLayoutGrid(canvas,regionLayout,false,left,top,right,bottom,zoom);
            if(workspace.Mode==EditorMode.Background)DrawLayoutGrid(canvas,regionLayout,true,left,top,right,bottom,zoom);
        }
        else if (workspace.Mode == EditorMode.Art && workspace.ArtPixels is { } art)''',1)
 method=r'''
    private void DrawRegionPlane(ICanvas canvas,LevelSceneRegionCache cache,ushort[,] plane,uint[] palette,
        float left,float top,float right,float bottom,float zoom,bool transparentZero)
    {
        // Layout cells are always 24 world units; chunk dimensions affect pixel scale only.
        float worldCell = LayoutCell;
        float pixelScale = worldCell / cache.ChunkPixelSize;
        int x0=Math.Clamp((int)Math.Floor(left/worldCell),0,plane.GetLength(0)),x1=Math.Clamp((int)Math.Ceiling(right/worldCell),0,plane.GetLength(0));
        int y0=Math.Clamp((int)Math.Floor(top/worldCell),0,plane.GetLength(1)),y1=Math.Clamp((int)Math.Ceiling(bottom/worldCell),0,plane.GetLength(1));
        for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++){
            if(!cache.TryGetChunk(plane[x,y],out byte[,]? chunk)||chunk is null)continue;
            float ox=x*worldCell,oy=y*worldCell;canvas.SaveState();canvas.Translate(ox,oy);
            DrawScene(canvas,chunk,palette,left-ox,top-oy,right-ox,bottom-oy,zoom,transparentZero,pixelScale);canvas.RestoreState();
        }
    }

'''
 s=s.replace('    private void DrawScene(ICanvas canvas, byte[,] pixels, uint[] palette,',method+'    private void DrawScene(ICanvas canvas, byte[,] pixels, uint[] palette,',1)
 s=s.replace('    private void DrawScene(ICanvas canvas, byte[,] pixels, uint[] palette,',method+'    private void DrawScene(ICanvas canvas, byte[,] pixels, uint[] palette,',1)
 s=s.replace('private void DrawScene(ICanvas canvas, byte[,] pixels, uint[] palette, float left, float top, float right, float bottom, float zoom, bool transparentZero)',
     'private void DrawScene(ICanvas canvas, byte[,] pixels, uint[] palette, float left, float top, float right, float bottom, float zoom, bool transparentZero, float pixelScale = LayoutCell / 128f)',1)
 s=s.replace('        const float scale = LayoutCell / 128f;', '        float scale = pixelScale;',1)
 p.write_text(s)

p=main; s=p.read_text()
old='''        bool s3kLayout = layoutFormatName.Equals("S3K", StringComparison.OrdinalIgnoreCase)
            || layoutFormatName.Equals("SKC", StringComparison.OrdinalIgnoreCase);'''
new=old+'''
        bool s2Layout = layoutFormatName.Equals("S2", StringComparison.OrdinalIgnoreCase)
            || layoutFormatName.Equals("S2NA", StringComparison.OrdinalIgnoreCase);'''
s=s.replace(old,new,1)
s=s.replace('if (layoutAsset is { Exists: true } && s3kLayout)','if (layoutAsset is { Exists: true } && (s3kLayout || s2Layout))',1)
s=s.replace('?? project.Settings.GetValueOrDefault("layoutcmp") ?? "Uncompressed";','?? project.Settings.GetValueOrDefault("layoutcmp") ?? (s2Layout ? "Kosinski" : "Uncompressed");',1)
s=s.replace('''                LayoutDocument layout = await Task.Run(() =>
                    LayoutCodec.Read(layoutBytes, LayoutGameFormat.Sonic3KCombined, byteOrder: byteOrder));
                _workspace.SetLayout(layout, LayoutGameFormat.Sonic3KCombined);''','''                LayoutGameFormat format = s2Layout ? LayoutGameFormat.Sonic2Combined : LayoutGameFormat.Sonic3KCombined;
                LayoutDocument layout = await Task.Run(() => LayoutCodec.Read(layoutBytes, format, byteOrder: byteOrder));
                _workspace.SetLayout(layout, format);''',1)
s=s.replace('''                status.Add($"Layout S3K carregado: {layout.Foreground.GetLength(0)}×{layout.Foreground.GetLength(1)} frente, {layout.Background.GetLength(0)}×{layout.Background.GetLength(1)} fundo.");''','''                status.Add($"Layout {format} carregado: {layout.Foreground.GetLength(0)}×{layout.Foreground.GetLength(1)} frente, {layout.Background.GetLength(0)}×{layout.Background.GetLength(1)} fundo.");''',1)
s=s.replace('''        if (objectFormat.Equals("S3K", StringComparison.OrdinalIgnoreCase)
            || objectFormat.Equals("SKC", StringComparison.OrdinalIgnoreCase))''','''        bool s2Objects = objectFormat.Equals("S2", StringComparison.OrdinalIgnoreCase) || objectFormat.Equals("S2NA", StringComparison.OrdinalIgnoreCase);
        if (s2Objects || objectFormat.Equals("S3K", StringComparison.OrdinalIgnoreCase)
            || objectFormat.Equals("SKC", StringComparison.OrdinalIgnoreCase))''',1)
s=s.replace('ObjectLayoutCodec.ReadSonic3K(objectBytes, byteOrder)','(s2Objects ? ObjectLayoutCodec.ReadSonic2(objectBytes, byteOrder) : ObjectLayoutCodec.ReadSonic3K(objectBytes, byteOrder))',1)
s=s.replace('_workspace.SetObjectSaveTarget(writableObjectAsset?.Path, byteOrder, objectCompression);','_workspace.SetObjectSaveTarget(writableObjectAsset?.Path, byteOrder, objectCompression, s2Objects ? "S2" : "S3K");',1)
s=s.replace('''            try { ringMarkers.AddRange(LevelMarkerCodec.ReadSonic3K(await File.ReadAllBytesAsync(asset.Path), byteOrder)); }''','''            try {
                byte[] rb=await File.ReadAllBytesAsync(asset.Path);
                string rc=level.Settings.GetValueOrDefault("ringcmp")??project.Settings.GetValueOrDefault("ringcmp")??"Uncompressed";
                rb=await Task.Run(()=>LevelGraphicsLoader.DecodeResource(rb,rc,project.GameVersion,asset.Path));
                if(project.GameVersion.Equals("S2",StringComparison.OrdinalIgnoreCase)||project.GameVersion.Equals("S2NA",StringComparison.OrdinalIgnoreCase))
                    ringMarkers.AddRange(Sonic2RingCodec.ExpandMarkers(Sonic2RingCodec.ReadGroups(rb,byteOrder)));
                else ringMarkers.AddRange(LevelMarkerCodec.ReadSonic3K(rb,byteOrder));
            }''',1)
old_integral = """                    byte[,] composed = LevelSceneComposer.ComposeForeground(sceneLayout, loadedGraphics.Pixels, blocks, chunks);
                    byte[,] background = LevelSceneComposer.ComposeBackground(sceneLayout, loadedGraphics.Pixels, blocks, chunks);
                    return (BlockCount: blocks.Count, ChunkCount: chunks.Count, Blocks: blocks, Chunks: chunks, Foreground: composed, Background: background);"""
old_fast = """                    byte[,] composed = LevelSceneComposerFast.ComposeForeground(sceneLayout, loadedGraphics.Pixels, blocks, chunks);
                    byte[,] background = LevelSceneComposerFast.ComposeBackground(sceneLayout, loadedGraphics.Pixels, blocks, chunks);
                    return (BlockCount: blocks.Count, ChunkCount: chunks.Count, Blocks: blocks, Chunks: chunks, Foreground: composed, Background: background);"""
if old_integral not in s and old_fast not in s and "SetRegionCache(new LevelSceneRegionCache" not in s:
    raise SystemExit("Composição integral não encontrada")
if old_integral in s:
    s = s.replace(old_integral, "                    return (BlockCount: blocks.Count, ChunkCount: chunks.Count, Blocks: blocks, Chunks: chunks);", 1)
elif old_fast in s:
    s = s.replace(old_fast, "                    return (BlockCount: blocks.Count, ChunkCount: chunks.Count, Blocks: blocks, Chunks: chunks);", 1)
# Preserve save-target configuration and replace only the original scene assignment.
old_scene_assignment = "_workspace.SetScenes(sceneData.Foreground, sceneData.Background);"
new_scene_assignment = """_workspace.SetRegionCache(new LevelSceneRegionCache(sceneLayout,loadedGraphics.Pixels,sceneData.Blocks,sceneData.Chunks,
                    ()=>MainThread.BeginInvokeOnMainThread(()=>_canvas.Invalidate()),48));"""
if old_scene_assignment not in s:
    raise SystemExit("Atribuição original de cenas não encontrada na MainPage.cs")
s=s.replace(old_scene_assignment,new_scene_assignment,1)
s=s.replace(
    'status.Add($"Fase montada: {sceneData.BlockCount} blocos, {sceneData.ChunkCount} chunks, frente e fundo com gráficos reais.");',
    'status.Add($"Renderização por regiões: {sceneData.BlockCount} blocos, {sceneData.ChunkCount} chunks; cache LRU de 48 regiões.");',
    1
)
s=s.replace('ObjectLayoutCodec.WriteSonic3K(_workspace.Objects, terminator: true, byteOrder: _workspace.ObjectLayoutByteOrder)',
'''(_workspace.ObjectLayoutFormat=="S2" ? ObjectLayoutCodec.WriteSonic2(_workspace.Objects,true,_workspace.ObjectLayoutByteOrder) :
                 ObjectLayoutCodec.WriteSonic3K(_workspace.Objects,true,_workspace.ObjectLayoutByteOrder))''',1)
s=s.replace('''AddBytes(archive, "Objects_S3K.bin", ObjectLayoutCodec.WriteSonic3K(_workspace.Objects));''','''AddBytes(archive,_workspace.ObjectLayoutFormat=="S2"?"Objects_S2.bin":"Objects_S3K.bin",
                        _workspace.ObjectLayoutFormat=="S2"?ObjectLayoutCodec.WriteSonic2(_workspace.Objects):ObjectLayoutCodec.WriteSonic3K(_workspace.Objects));''',1)
main.write_text(s)

# Imported standalone files must also release an old zone cache.
w=ed/"EditorWorkspace.cs"; ws=w.read_text()
ix=ws.index("    public void SetImportedFile(")
ws=ws[:ix]+ws[ix:].replace("        ArtPixels = null; ScenePixels = null; BackgroundScenePixels = null;",
    "        ArtPixels = null; ScenePixels = null; BackgroundScenePixels = null; RegionCache?.Clear(); RegionCache=null;",1)
w.write_text(ws)

tests=r/"SonLVL.Core.Tests/Program.cs"; t=tests.read_text()
# The S3K composition fixture uses block tile 1; provide two 8x8 tiles so
# tile index 1 exists and fill that second tile with palette index 1.
t=t.replace(
    "byte[,] oneTilePixels = new byte[8, 8];\nfor (int y = 0; y < 8; y++) for (int x = 0; x < 8; x++) oneTilePixels[x, y] = 1;",
    "byte[,] oneTilePixels = new byte[16, 8];\nfor (int y = 0; y < 8; y++) for (int x = 8; x < 16; x++) oneTilePixels[x, y] = 1;"
)
if "byte[,] oneTilePixels = new byte[16, 8];" not in t:
 raise SystemExit("Não foi possível corrigir a fixture S3K de composição.")
tests.write_text(t)
if "Sonic 2 objects flags round-trip" not in t:
 t+=r'''

var s2o=new[]{new LevelObject(0x1234,0x567,0x2A,0x81,true,true,false,true,true)};
if(!ObjectLayoutCodec.ReadSonic2(ObjectLayoutCodec.WriteSonic2(s2o)).SequenceEqual(s2o))throw new Exception("Sonic 2 objects flags round-trip");
var s2r=new[]{new Sonic2RingGroup(100,200,4,false),new Sonic2RingGroup(300,400,2,true)};
var s2ringBytes=Sonic2RingCodec.WriteGroups(s2r);
var s2rr=Sonic2RingCodec.ReadGroups(s2ringBytes);
if(!s2rr.SequenceEqual(s2r)||Sonic2RingCodec.ExpandMarkers(s2rr).Count!=6)throw new Exception("Sonic 2 rings round-trip");
if(s2ringBytes.Length!=s2r.Length*4+2||s2ringBytes[^2]!=0xFF||s2ringBytes[^1]!=0xFF)throw new Exception("Sonic 2 ring terminator format");
var vanillaRingBytes=File.ReadAllBytes(Path.Combine(Environment.CurrentDirectory,"s2disasm-master","level","rings","EHZ_1.bin"));
if(Sonic2RingCodec.ReadGroups(vanillaRingBytes).Count==0)throw new Exception("Sonic 2 vanilla EHZ rings decode");
if(LevelSceneComposer.ComposeChunk(0,dualPixels,twoBlocks,twoChunks).GetLength(0)!=128)throw new Exception("Lazy region compose");
'''
 tests.write_text(t)
print("Sonic 2 + region patch applied.")
