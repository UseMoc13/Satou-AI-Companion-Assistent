using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;

namespace Satou.Desktop;

// A bounded text-only configuration. Never use values as command IDs,
// permission grants, shell paths or model prompts.
internal static class CapriDialogueBank
{
    internal static string? Root;
    internal const int MaxBytes=131072;
    internal static string DefaultPath(string root)=>Path.Combine(root,"config","capri-dialogue.defaults.json");
    internal static string UserPath(string root)=>Path.Combine(root,"workspace","avatar","capri-dialogue.json");
    internal static bool ValidText(string? v)=>v!=null && v.Length is >=8 and <=160 &&
        v==v.Trim() && v.All(c=>!char.IsControl(c) && !char.IsSurrogate(c) &&
            System.Globalization.CharUnicodeInfo.GetUnicodeCategory(c) is not
                (System.Globalization.UnicodeCategory.Format or System.Globalization.UnicodeCategory.LineSeparator or
                 System.Globalization.UnicodeCategory.ParagraphSeparator or System.Globalization.UnicodeCategory.PrivateUse or
                 System.Globalization.UnicodeCategory.OtherNotAssigned) &&
            (c==' ' || !char.IsWhiteSpace(c)));
    internal static Dictionary<string,string> Parse(string raw)
    {
        if(Encoding.UTF8.GetByteCount(raw)>MaxBytes)throw new FormatException("File terlalu besar.");
        using var doc=JsonDocument.Parse(raw.TrimStart('\uFEFF'),new JsonDocumentOptions{MaxDepth=4});
        var obj=doc.RootElement;
        if(obj.ValueKind!=JsonValueKind.Object || obj.EnumerateObject().Count()!=2 ||
            !obj.TryGetProperty("version",out var version) || !version.TryGetInt32(out int v) || v!=1 ||
            !obj.TryGetProperty("phrases",out var phrases) || phrases.ValueKind!=JsonValueKind.Object)
            throw new FormatException("Schema version/phrases tidak valid.");
        var result=new Dictionary<string,string>(StringComparer.Ordinal);
        foreach(var pair in phrases.EnumerateObject())
        {
            if(pair.Value.ValueKind!=JsonValueKind.String || !ValidText(pair.Value.GetString()) ||
                !result.TryAdd(pair.Name,pair.Value.GetString()!))
                throw new FormatException("ID duplikat atau teks tidak valid.");
        }
        return result;
    }
    internal static string ReadRaw(string path)
    {
        if(!CapriHeadPatPreferences.SafePath(path))throw new IOException("Path tidak aman.");
        using var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.ReadWrite|FileShare.Delete);
        if(stream.Length>MaxBytes)throw new FormatException("File terlalu besar.");
        using var reader=new StreamReader(stream,new UTF8Encoding(false,true));
        char[] buffer=new char[MaxBytes+1];
        int count=reader.ReadBlock(buffer,0,buffer.Length);
        if(count>MaxBytes)throw new FormatException("File terlalu besar.");
        string raw=new string(buffer,0,count);
        if(Encoding.UTF8.GetByteCount(raw)>MaxBytes)throw new FormatException("File terlalu besar.");
        return raw;
    }
    internal static Dictionary<string,string> Read(string path)=>Parse(ReadRaw(path));
    internal static Dictionary<string,string> Merged(string root,out bool invalid)
    {
        var baseline=Read(DefaultPath(root));
        invalid=false;
        try
        {
            var custom=Read(UserPath(root));
            if(custom.Keys.Any(k=>!baseline.ContainsKey(k)))throw new FormatException("ID tidak dikenal.");
            Dictionary<string,string> previous;
            try{previous=Read(Path.Combine(root,"config","capri-dialogue.migration-v1.json"));}
            catch(FileNotFoundException){previous=new Dictionary<string,string>(StringComparer.Ordinal);}
            catch(DirectoryNotFoundException){previous=new Dictionary<string,string>(StringComparer.Ordinal);}
            foreach(var pair in custom)
            {
                // Ignore only an untouched phrase copied from the old defaults.
                // Any owner-edited value remains an explicit override.
                if(previous.TryGetValue(pair.Key,out var oldValue) && oldValue==pair.Value &&
                    baseline.TryGetValue(pair.Key,out var newValue) && newValue!=pair.Value)continue;
                baseline[pair.Key]=pair.Value;
            }
        }
        catch(FileNotFoundException){}
        catch(DirectoryNotFoundException){}
        catch(Exception e) when(e is IOException or UnauthorizedAccessException or FormatException or JsonException or InvalidOperationException or ArgumentException)
        {invalid=true;}
        return baseline;
    }
    internal static string Phrase(string id,string fallback)
    {
        if(string.IsNullOrWhiteSpace(Root) || fallback.Length==0)return fallback;
        try
        {
            var baseline=Read(DefaultPath(Root));
            if(!baseline.TryGetValue(id,out var original) || original!=fallback)return fallback;
            var merged=Merged(Root,out _);
            return merged.TryGetValue(id,out var value)?value:fallback;
        }
        catch(Exception e) when(e is IOException or UnauthorizedAccessException or FormatException or JsonException or InvalidOperationException or ArgumentException)
        {return fallback;}
    }
    internal static string Serialize(Dictionary<string,string> phrases)=>
        JsonSerializer.Serialize(new {version=1,phrases},new JsonSerializerOptions{
            WriteIndented=true,Encoder=System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping})+"\n";
    internal static void Save(string root,string raw)
    {
        var baseline=Read(DefaultPath(root));
        var values=Parse(raw);
        if(values.Keys.Any(k=>!baseline.ContainsKey(k)))throw new FormatException("ID tidak dikenal.");
        string path=UserPath(root);
        if(!CapriHeadPatPreferences.SafePath(path))throw new IOException("Path tidak aman.");
        // Keep a complete owner-editable file for bulk personality changes.
        // Newly introduced IDs still fall back to the shipped catalogue.
        foreach(var pair in values)baseline[pair.Key]=pair.Value;
        string content=Serialize(baseline);
        string folder=Path.GetDirectoryName(path)!;
        Directory.CreateDirectory(folder);
        string temp=Path.Combine(folder,".dialogue-"+Guid.NewGuid().ToString("N")+".tmp");
        try
        {
            using(var stream=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None))
                stream.Write(new UTF8Encoding(false).GetBytes(content));
            if(!CapriHeadPatPreferences.SafePath(path))throw new IOException("Path tidak aman.");
            File.Move(temp,path,true);
        }
        finally{if(File.Exists(temp))File.Delete(temp);}
    }
}
