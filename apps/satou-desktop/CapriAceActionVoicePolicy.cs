using System;

namespace Satou.Desktop;

internal static class CapriAceActionVoicePolicy
{
    internal static readonly string[] Cues={"attached","already-attached","choose","missing","permission","mismatch","busy","no-target","changed","cancelled","unverified","close-unverified","maximize","minimize","restore","close","already","foreground","transfer-blocked","geometry","action-received","avatar-info","bulk-complete","bulk-partial","avatar-stop","avatar-dance-a","avatar-dance-b","avatar-hop-a","avatar-hop-b","avatar-face-a","avatar-face-b","avatar-motion-a","avatar-motion-b","avatar-body-a","avatar-body-b","avatar-floating-a","avatar-floating-b","avatar-sequence-a","avatar-sequence-b","avatar-mode-already","avatar-control-off","avatar-mode-blocked","avatar-locked","avatar-failed","avatar-release-a","avatar-release-b","avatar-reset","avatar-busy","avatar-dance-c","avatar-hop-c","avatar-face-c","avatar-motion-c","avatar-dance-cheerful","avatar-hop-cheerful","avatar-face-cheerful","avatar-motion-cheerful","avatar-dance-focused","avatar-hop-focused","avatar-face-focused","avatar-motion-focused","avatar-dance-sleepy","avatar-hop-sleepy","avatar-face-sleepy","avatar-motion-sleepy","window-focus","living-start-a","living-start-b","living-start-c","living-talk-a","living-talk-b","living-talk-c","living-talk-d","living-talk-e","living-talk-playful","living-talk-sleepy",
        "living-talk-small-win","living-talk-soundtrack","living-talk-odd-idea","living-talk-plot-twist","living-talk-breather","living-talk-curiosity",
        "living-start-morning","living-start-afternoon","living-start-evening","living-start-night"};
    internal static bool Valid(string cue)=>Array.IndexOf(Cues,cue)>=0;
    // Finite text/voice pairs, mirrored exactly by the Python bank.
    internal static string Phrase(string cue)=>CapriDialogueBank.Phrase("ace."+cue,DefaultPhrase(cue));
    internal static string DefaultPhrase(string cue)=>cue switch
    {
        "attached"=>"Aku sudah masuk ke jendelanya.",
        "already-attached"=>"Aku sudah berada di jendela itu.",
        "choose"=>"Pilih jendela yang kamu inginkan, ya.",
        "missing"=>"Aku belum menemukan jendelanya. Tampilkan dulu, ya.",
        "permission"=>"Izin kontrol jendelanya belum aktif.",
        "mismatch"=>"Itu bukan jendela yang sedang kurasuki.",
        "busy"=>"Aku masih sibuk. Coba lagi sebentar.",
        "no-target"=>"Aku belum merasuki jendela. Pilih target dulu, ya.",
        "changed"=>"Jendelanya berubah atau sudah tidak tersedia.",
        "cancelled"=>"Oke, kubatalkan.",
        "unverified"=>"Aku belum bisa memastikan hasil aksinya.",
        "close-unverified"=>"Jendelanya belum tertutup. Periksa dialog penyimpanan, ya.",
        "maximize"=>"Sudah, jendelanya sekarang maksimal.",
        "minimize"=>"Sudah, jendelanya diminimalkan.",
        "restore"=>"Sudah, ukuran jendelanya kembali normal.",
        "close"=>"Sudah, jendelanya tertutup.",
        "already"=>"Jendelanya sudah dalam keadaan yang kamu minta.",
        "foreground"=>"Pilih jendela yang ingin kurasuki.",
        "transfer-blocked"=>"Aku masih merasuki jendela ini. Minta aku keluar dulu.",
        "geometry"=>"Sudah, jendelanya kuatur sesuai permintaan.",
        "action-received"=>"Oke, perintah avatarmu kuterima.",
        "avatar-info"=>"Informasinya ada di chat, ya.",
        "bulk-complete"=>"Beres, semua target sudah sesuai perintahmu.",
        "bulk-partial"=>"Ada jendela yang belum berhasil kuatur. Cek hasilnya di chat, ya.",
        "avatar-stop"=>"Oke, aksi avatarnya kuhentikan.",
        "avatar-dance-a"=>"Ayo, aku coba menari!",
        "avatar-dance-b"=>"Oke, lihat nih, aku mau joget.",
        "avatar-hop-a"=>"Hop! Aku coba lompat.",
        "avatar-hop-b"=>"Siap, satu lompatan!",
        "avatar-face-a"=>"Hehe, aku coba ekspresinya.",
        "avatar-face-b"=>"Oke, lihat wajahku.",
        "avatar-motion-a"=>"Baik, aku coba gerakannya.",
        "avatar-motion-b"=>"Oke, aku bergerak dulu.",
        "avatar-body-a"=>"Oke, aku kembali ke bentuk tubuhku.",
        "avatar-body-b"=>"Baik, aku coba berubah ke mode Body.",
        "avatar-floating-a"=>"Oke, aku berubah jadi wajah saja.",
        "avatar-floating-b"=>"Aku coba kembali jadi wajah melayang.",
        "avatar-sequence-a"=>"Oke, aku lakukan urutannya satu per satu.",
        "avatar-sequence-b"=>"Baik, aku mulai dari langkah pertama.",
        "avatar-mode-already"=>"Aku sudah berada di mode itu.",
        "avatar-control-off"=>"Kontrol avatarku sedang dimatikan. Aktifkan dulu di Settings.",
        "avatar-mode-blocked"=>"Aksi itu tidak tersedia di modeku sekarang. Ubah mode avatar dulu, ya.",
        "avatar-locked"=>"Gerakanku sedang dikunci. Lepaskan kuncinya dulu.",
        "avatar-failed"=>"Aku belum berhasil menjalankan aksi itu.",
        "avatar-release-a"=>"Baik, aku coba keluar dari jendela ini.",
        "avatar-release-b"=>"Oke, aku coba lepaskan possession.",
        "avatar-reset"=>"Oke, ekspresi asli kupulihkan.",
        "avatar-busy"=>"Aku belum bisa melakukan itu sekarang. Coba lagi setelah aktivitas atau transisiku selesai.",
        "avatar-dance-c"=>"Aku coba joget sebentar, ya.",
        "avatar-hop-c"=>"Oke, aku coba melompat.",
        "avatar-face-c"=>"Aku coba ekspresi itu, ya.",
        "avatar-motion-c"=>"Aku coba lakukan gerakan itu, ya.",
        "avatar-dance-cheerful"=>"Asyik, waktunya joget!",
       "avatar-hop-cheerful"=>"Ayo, aku coba lompat!",
       "avatar-face-cheerful"=>"Hehe, perhatikan wajahku!",
       "avatar-motion-cheerful"=>"Seru juga! Aku coba gerakannya.",
       "avatar-dance-focused"=>"Baik, aku mulai menari sebentar.",
       "avatar-hop-focused"=>"Baik, aku coba melompat.",
       "avatar-face-focused"=>"Oke, aku coba ekspresi itu.",
       "avatar-motion-focused"=>"Baik, aku ikuti gerakan yang kamu minta.",
       "avatar-dance-sleepy"=>"Hmm, aku coba joget sebentar, ya.",
       "avatar-hop-sleepy"=>"Hmm, aku coba lompat, ya.",
       "avatar-face-sleepy"=>"Hmm, lihat ekspresiku, ya.",
       "avatar-motion-sleepy"=>"Oke, aku coba bergerak sebentar.",
        "window-focus"=>"Sudah, jendelanya sekarang aktif.",
        "living-start-a"=>"Hei, aku sudah siap menemanimu.",
        "living-start-b"=>"Hei, aku balik. Kalau ada yang seru, aku siap nyimak.",
        "living-start-c"=>"Aku nongol lagi. Santai, aku nggak bawa daftar tugas.",
        "living-talk-a"=>"Hei, mau ngobrol sebentar?",
        "living-talk-b"=>"Aku lagi senggang. Ada cerita yang pengin kamu lempar ke sini?",
        "living-talk-c"=>"Ada hal menarik yang ingin kamu ceritakan?",
        "living-talk-d"=>"Kalau sedang santai, kita bisa ngobrol sedikit.",
        "living-talk-e"=>"Hmm, kamu lagi ingin ngobrol tentang apa?",
        "living-talk-playful"=>"Hei, aku lagi pengin dengar cerita seru. Ada yang mau kamu bagi?",
        "living-talk-sleepy"=>"Hmm, kalau mau, kita ngobrol santai saja.",
        "living-talk-small-win"=>"Ada kemenangan kecil hari ini? Kalau mau, aku pengin dengar.",
        "living-talk-soundtrack"=>"Kalau hari ini punya lagu tema, kamu pilih apa? Mau bahas?",
        "living-talk-odd-idea"=>"Aku punya pertanyaan iseng. Mau bayangin satu fitur aneh buat desktop?",
        "living-talk-plot-twist"=>"Hari ini ada kejadian yang bikin kamu bilang, lah kok bisa? Mau cerita?",
        "living-talk-breather"=>"Kalau lagi pengin ngobrol pelan-pelan, kita bisa bahas momen paling adem hari ini.",
        "living-talk-curiosity"=>"Ada hal yang bikin kamu penasaran belakangan ini? Boleh kita obrolin.",
        "living-start-morning"=>"Selamat pagi! Aku sudah siap menemanimu.",
        "living-start-afternoon"=>"Selamat siang! Aku siap kalau kamu membutuhkanku.",
        "living-start-evening"=>"Selamat sore! Semoga harimu berjalan baik.",
        "living-start-night"=>"Selamat malam. Aku di sini kalau kamu ingin ditemani.",
        _=>""
    };
    internal readonly record struct Feedback(string Text,string Cue);
    // The audible sentence is always the first line. Local details can be
    // longer or target-specific, and never enter the finite audio bank.
    internal static Feedback Result(string cue,string detail)
    {
        string phrase=Phrase(cue);
        if(phrase.Length==0)return new Feedback(detail,"");
        if(string.IsNullOrWhiteSpace(detail) || detail==phrase)return new Feedback(phrase,cue);
        if(detail.StartsWith(phrase+"\r\n",StringComparison.Ordinal))return new Feedback(detail,cue);
        return new Feedback(phrase+"\r\n\r\n"+detail,cue);
    }
    internal static bool SpeechFirst(string action)=>CapriBodySequencePolicy.TryWire(action,out _) ||
        CapriAceFacePolicy.TryId(action,out _) ||
        (CapriAvatarCommandPolicy.TryId(action,out _) && action is not ("help" or "status" or "stop" or "possess"));
    internal static bool AudioId(string? id)
    {
        if(id==null || id.Length!=41 || !id.StartsWith("acevoice-",StringComparison.Ordinal))return false;
        foreach(char c in id.AsSpan(9))if(!(c is >= '0' and <= '9' or >= 'a' and <= 'f'))return false;
        return true;
    }
    internal static bool AudioOutcome(string value)=>value is "completed" or "cancelled" or "failed" or "rejected";
    internal static bool CanStartAfterSpeech(string expectedId,string receivedId,string outcome,bool idle,bool valid,long now,long deadline)=>
        AudioId(expectedId) && expectedId==receivedId && outcome=="completed" && idle && valid && now<deadline;
    internal static string MoodStyle(CapriMood mood,bool enabled)=>!enabled?"neutral":mood switch
    {
        CapriMood.Happy or CapriMood.Playful=>"cheerful",
        CapriMood.Curious or CapriMood.Focused=>"focused",
        CapriMood.Sleepy=>"sleepy",
        _=>"neutral"
    };
    private static string ExpressiveGroup(string action)=>action=="dance"?"dance":action=="hop"?"hop":
        action.StartsWith("face-",StringComparison.Ordinal) && action is not ("face-left" or "face-right")?"face":"motion";
    internal static Feedback SelectContextual(string status,string action,int variant,string mode,CapriMood mood,bool moodEnabled)
    {
        // Preserve all existing silence slots, failures, mode transitions,
        // sequences and security outcomes. Mood can change wording only.
        var baseline=SelectLocal(status,action,variant,mode);
        string style=MoodStyle(mood,moodEnabled);
        if(style=="neutral" || (variant&int.MaxValue)%3!=0 || Local(status,action)!="action-received" ||
            action is "body" or "face" or "release" or "sequence" or "face-reset" ||
            action.StartsWith("plan:",StringComparison.Ordinal))return baseline;
        string cue="avatar-"+ExpressiveGroup(action)+"-"+style;
        if(!Valid(cue))return baseline;
        return new Feedback(Phrase(cue),baseline.Cue.Length==0?"":cue);
    }
    internal static Feedback SelectLocal(string status,string action,int variant,string mode="natural")
    {
        var selected=SelectNatural(status,action,variant);
        if(!CapriAceResponsePreferences.Valid(mode))mode="silent";
        if(mode=="silent")return selected with {Cue=""};
        bool expressive=Local(status,action)=="action-received" &&
            action is not ("body" or "face" or "release" or "sequence" or "face-reset") &&
            !action.StartsWith("plan:",StringComparison.Ordinal);
        if(mode=="minimal" && expressive)return selected with {Cue=""};
        if(mode=="always" && expressive && selected.Cue.Length==0)
        {
            // The silent third slot already has a finite phrase in the bank.
            string group=action=="dance"?"dance":action=="hop"?"hop":action.StartsWith("face-",StringComparison.Ordinal) &&
                action is not ("face-left" or "face-right")?"face":"motion";
            return new Feedback(selected.Text,"avatar-"+group+"-c");
        }
        return selected;
    }
    internal static bool AllowsCue(string mode,string cue)
    {
        if(!Valid(cue) || !CapriAceResponsePreferences.Valid(mode) || mode=="silent")return false;
        if(mode!="minimal")return true;
        return !cue.StartsWith("avatar-dance-",StringComparison.Ordinal) &&
            !cue.StartsWith("avatar-hop-",StringComparison.Ordinal) &&
            !cue.StartsWith("avatar-face-",StringComparison.Ordinal) &&
            !cue.StartsWith("avatar-motion-",StringComparison.Ordinal);
    }
    private static Feedback SelectNatural(string status,string action,int variant)
    {
        string fallback=CapriAceNaturalPolicy.Reply(status,action);
        string old=Local(status,action);
        string cue=old;
        int slot=(variant&int.MaxValue)%3;
        string Pick(string group)=>"avatar-"+group+(slot==1?"-b":"-a");
        if(old=="avatar-info")return new Feedback(Phrase(old)+"\r\n\r\n"+fallback,old);
        if(old=="already")cue="avatar-mode-already";
        else if(old=="permission")cue="avatar-control-off";
        else if(old=="busy")
            cue=status.Contains("MODE_UNSUPPORTED")?"avatar-mode-blocked":status.Contains("LOCK")?"avatar-locked":"avatar-busy";
        else if(old=="unverified")cue="avatar-failed";
        else if(old=="action-received")
        {
            if(action=="body")cue=Pick("body");
            else if(action=="face")cue=Pick("floating");
            else if(action=="release")cue=Pick("release");
            else if(action=="sequence" || action.StartsWith("plan:",StringComparison.Ordinal))cue=Pick("sequence");
            else if(action=="face-reset")cue="avatar-reset";
            else
            {
                string group=action=="dance"?"dance":action=="hop"?"hop":action.StartsWith("face-",StringComparison.Ordinal) &&
                    action is not ("face-left" or "face-right")?"face":"motion";
                // One of three expressive acknowledgements is intentionally silent.
                if(slot==2)return new Feedback(Phrase("avatar-"+group+"-c"),"");
                cue=Pick(group);
            }
        }
        return cue.Length==0?new Feedback(fallback,""):new Feedback(Phrase(cue),cue);
    }
    internal static string Window(string status,string action)
    {
        if(status.StartsWith("PENDING",StringComparison.Ordinal))return "";
        if(status=="MONITOR_LIST" && action=="monitor-list" || status=="WINDOW_STATUS" && action=="window-status")return "avatar-info";
        if(status.StartsWith("VERIFIED",StringComparison.Ordinal))return action=="focus"?"window-focus":
            action is "maximize" or "minimize" or "restore" or "close"?action:
            (CapriAceWindowControlPolicy.IsGeometry(action)||CapriAceWindowControlPolicy.IsMonitorMove(action)||action=="undo-geometry")?"geometry":"unverified";
        if(status.StartsWith("ALREADY",StringComparison.Ordinal))return "already";
        if(status.Contains("NO_POSSESSION"))return "no-target";
        if(status.Contains("TARGET_MISMATCH"))return "mismatch";
        if(status.Contains("CONTROL_OFF"))return "permission";
        if(status.Contains("TARGET_CHANGED"))return "changed";
        if(status.Contains("BUSY") || status.Contains("CAPRI_INACTIVE"))return "busy";
        if(status.StartsWith("CANCELLED",StringComparison.Ordinal))return "cancelled";
        return action=="close"?"close-unverified":"unverified";
    }
    internal static string Local(string status,string action)
    {
        if(status.StartsWith("BLOCKED",StringComparison.Ordinal))
            return status.Contains("CONTROL_OFF")?"permission":"busy";
        if(status.StartsWith("NOT_",StringComparison.Ordinal) || status.StartsWith("INVALID",StringComparison.Ordinal))return "unverified";
        if(action is "help" or "status")return "avatar-info";
        if(action=="possess" && status.StartsWith("PENDING",StringComparison.Ordinal))return ""; // selection timer owns the next step.
        if(status.StartsWith("STOP_REQUESTED",StringComparison.Ordinal))return "avatar-stop";
        if(status.StartsWith("ALREADY",StringComparison.Ordinal))return "already";
        if(status.StartsWith("STARTED",StringComparison.Ordinal) || status.StartsWith("REQUESTED",StringComparison.Ordinal) ||
            status.StartsWith("VERIFIED",StringComparison.Ordinal) || status.StartsWith("QUEUED",StringComparison.Ordinal) ||
            status.StartsWith("RESET",StringComparison.Ordinal) || status.EndsWith(" · STARTED",StringComparison.Ordinal))return "action-received";
        return "";
    }
    internal static string Possession(string status)
    {
        if(status.StartsWith("ATTACHED",StringComparison.Ordinal) || status.StartsWith("TRANSFERRED",StringComparison.Ordinal))return "attached";
        if(status.StartsWith("ALREADY",StringComparison.Ordinal))return "already-attached";
        if(status is "AMBIGUOUS" or "TARGET_LIST" or "ENUMERATION_INCOMPLETE_CHOICE")return "choose";
        if(status is "NOT_FOUND" or "ENUMERATION_INCOMPLETE")return "missing";
        if(status.Contains("CONTROL_OFF"))return "avatar-control-off";
        if(status.Contains("TARGET_CHANGED") || status.Contains("TARGET_LOST"))return "changed";
        if(status.Contains("lepaskan possession"))return "transfer-blocked";
        if(status.Contains("kedaluwarsa"))return "choose";
        if(status.StartsWith("CANCELLED",StringComparison.Ordinal))return "cancelled";
        if(status.StartsWith("BLOCKED",StringComparison.Ordinal))return "busy";
        if(status.StartsWith("NOT_STARTED",StringComparison.Ordinal) || status.StartsWith("INVALID",StringComparison.Ordinal))return "unverified";
        return "";
    }
}


// Local feedback preference only. It cannot grant actions or bypass voice guards.
internal static class CapriAceResponsePreferences
{
    internal static readonly string[] Modes={"silent","minimal","natural","always"};
    internal static bool Valid(string? mode)=>mode is "silent" or "minimal" or "natural" or "always";
    internal static string PathFor(string root)=>System.IO.Path.Combine(root,"workspace","avatar","capri-action-response-v1.txt");
    internal static string Parse(string? value)=>Valid(value)?value!:"silent";
    internal static string Load(string? root)
    {
        if(string.IsNullOrWhiteSpace(root))return "silent";
        try
        {
            string path=PathFor(root);
            if(!CapriHeadPatPreferences.SafePath(path))return "silent";
            using var stream=new System.IO.FileStream(path,System.IO.FileMode.Open,System.IO.FileAccess.Read,System.IO.FileShare.Read);
            if(stream.Length is <5 or >7)return "silent";
            var bytes=new byte[(int)stream.Length];
            stream.ReadExactly(bytes);
            return Parse(System.Text.Encoding.ASCII.GetString(bytes));
        }
        catch(System.IO.FileNotFoundException){return "natural";}
        catch(System.IO.DirectoryNotFoundException){return "natural";}
        catch(Exception ex) when(ex is System.IO.IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException or System.Security.SecurityException)
        {return "silent";}
    }
    internal static bool Save(string? root,string mode)=>!string.IsNullOrWhiteSpace(root) && Valid(mode) &&
        CapriHeadPatPreferences.SaveText(PathFor(root),mode);
}
