using Android.App;
using Android.Content;
using Android.Provider;

namespace SonLVL.Mobile;

/// <summary>Asks for a project folder (Storage Access Framework) and copies it, with all subfolders.</summary>
public static class FolderImporter
{
    public const int RequestCode = 7412;
    private static TaskCompletionSource<Android.Net.Uri?>? _pending;

    public static void Complete(Android.Net.Uri? uri) => _pending?.TrySetResult(uri);

    public static Task<Android.Net.Uri?> PickAsync()
    {
        var activity = Microsoft.Maui.ApplicationModel.Platform.CurrentActivity
            ?? throw new InvalidOperationException("Tela do Android indisponível.");
        _pending?.TrySetResult(null);
        _pending = new TaskCompletionSource<Android.Net.Uri?>();
        activity.StartActivityForResult(new Intent(Intent.ActionOpenDocumentTree), RequestCode);
        return _pending.Task;
    }

    public static Task<string> CopyAsync(Android.Net.Uri tree, string destination) => Task.Run(() =>
    {
        var resolver = Android.App.Application.Context.ContentResolver!;
        string root = Path.GetFullPath(destination) + Path.DirectorySeparatorChar;
        Directory.CreateDirectory(destination);
        var pending = new Stack<(string Id, string Folder)>();
        pending.Push((DocumentsContract.GetTreeDocumentId(tree)!, destination));
        int files = 0;
        long bytes = 0;
        while (pending.Count > 0)
        {
            var (id, folder) = pending.Pop();
            var children = DocumentsContract.BuildChildDocumentsUriUsingTree(tree, id)!;
            using var cursor = resolver.Query(children, new[]
            {
                DocumentsContract.Document.ColumnDocumentId,
                DocumentsContract.Document.ColumnDisplayName,
                DocumentsContract.Document.ColumnMimeType
            }, null, null, null) ?? throw new IOException("Não foi possível ler a pasta.");
            while (cursor.MoveToNext())
            {
                string childId = cursor.GetString(0)!;
                string name = cursor.GetString(1)!;
                if (name is ".git" or "." or "..") continue;
                string target = Path.GetFullPath(Path.Combine(folder, name));
                if (!target.StartsWith(root, StringComparison.Ordinal)) continue;
                if (cursor.GetString(2) == DocumentsContract.Document.MimeTypeDir)
                {
                    Directory.CreateDirectory(target);
                    pending.Push((childId, target));
                    continue;
                }
                if (++files > 50000) throw new InvalidDataException("A pasta tem arquivos demais. Escolha só a pasta do projeto.");
                var document = DocumentsContract.BuildDocumentUriUsingTree(tree, childId)!;
                using var input = resolver.OpenInputStream(document) ?? throw new IOException("Falha ao ler " + name);
                using var output = File.Create(target);
                input.CopyTo(output);
                bytes += output.Length;
                if (bytes > 1024L * 1024 * 1024) throw new InvalidDataException("A pasta passa de 1 GB.");
            }
        }
        return destination;
    });
}
