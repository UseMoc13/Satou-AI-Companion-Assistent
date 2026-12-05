using System;

namespace Satou.Desktop;

internal static class CapriAceActionVoicePolicy
{
    internal static readonly string[] Cues={"attached","already-attached","choose","missing","permission","mismatch","busy","no-target","changed","cancelled","unverified","close-unverified","maximize","minimize","restore","close","already","foreground","transfer-blocked","geometry","action-received","avatar-info","bulk-complete","bulk-partial","avatar-stop","avatar-dance-a","avatar-dance-b","avatar-hop-a","avatar-hop-b","avatar-face-a","avatar-face-b","avatar-motion-a","avatar-motion-b","avatar-body-a","avatar-body-b","avatar-floating-a","avatar-floating-b","avatar-sequence-a","avatar-sequence-b","avatar-mode-already","avatar-control-off","avatar-mode-blocked","avatar-locked","avatar-failed","avatar-release-a","avatar-release-b","avatar-reset","avatar-busy","avatar-dance-c","avatar-hop-c","avatar-face-c","avatar-motion-c","avatar-dance-cheerful","avatar-hop-cheerful","avatar-face-cheerful","avatar-motion-cheerful","avatar-dance-focused","avatar-hop-focused","avatar-face-focused","avatar-motion-focused","avatar-dance-sleepy","avatar-hop-sleepy","avatar-face-sleepy","avatar-motion-sleepy","window-focus","pc-focus-success","pc-focus-missing","pc-focus-choose","pc-action-cancelled","pc-action-failed","living-start-a","living-start-b","living-start-c","living-talk-a","living-talk-b","living-talk-c","living-talk-d","living-talk-e","living-talk-playful","living-talk-sleepy",
        "living-talk-small-win","living-talk-soundtrack","living-talk-odd-idea","living-talk-plot-twist","living-talk-breather","living-talk-curiosity","living-chatter-tease","living-chatter-observe","living-chatter-prank","living-chatter-smirk","living-chatter-snack","living-chatter-bored","living-chatter-yawn","living-chatter-quiet",
        "living-start-morning","living-start-afternoon","living-start-evening","living-start-night"};
    internal static bool Valid(string cue)=>Array.IndexOf(Cues,cue)>=0;
    // Finite text/voice pairs, mirrored exactly by the Python bank.
    internal static string Phrase(string cue)=>CapriDialogueBank.Phrase("ace."+cue,DefaultPhrase(cue));
    internal static string DefaultPhrase(string cue)=>cue switch
    {
        "attached"=>"Sudah, aku masuk ke jendelanya.",
        "already-attached"=>"Aku sudah di jendela itu, santai.",
        "choose"=>"Pilih jendelanya dulu, choom.",
        "missing"=>"Jendelanya belum kelihatan. Buka dulu, dong.",
        "permission"=>"Kontrol jendelanya masih dikunci. Cek izin di Settings.",
        "mismatch"=>"Itu bukan jendela yang sedang kurasuki.",
        "busy"=>"Lagi ada urusan. Kasih aku sebentar.",
        "no-target"=>"Belum ada jendela yang kupilih. Tentukan targetnya dulu.",
        "changed"=>"Jendelanya berubah atau sudah tidak tersedia.",
        "cancelled"=>"Oke, kubatalkan.",
        "unverified"=>"Belum bisa kupastikan aksinya berhasil.",
        "close-unverified"=>"Jendelanya belum tertutup. Cek dulu, mungkin masih ada dialog yang nunggu jawaban.",
        "maximize"=>"Nah, jendelanya sudah kubesarkan.",
        "minimize"=>"Sip, jendelanya sudah minggir.",
        "restore"=>"Sudah, ukurannya balik seperti semula.",
        "close"=>"Sudah, jendelanya tertutup.",
        "already"=>"Itu sudah dalam posisi yang kamu mau.",
        "foreground"=>"Jendela mana yang mau kuambil alih?",
        "transfer-blocked"=>"Aku masih pegang jendela ini. Suruh aku keluar dulu kalau mau pindah.",
        "geometry"=>"Beres. Posisi dan ukurannya sudah kuatur.",
        "action-received"=>"Oke, perintahnya kutangkap.",
        "avatar-info"=>"Detailnya ada di chat. Cek sana.",
        "bulk-complete"=>"Beres. Semua target sudah sesuai.",
        "bulk-partial"=>"Nggak semuanya beres. Cek detail yang gagal di chat.",
        "avatar-stop"=>"Oke, cukup. Gerakanku kuhentikan.",
        "avatar-dance-a"=>"Ayo, aku coba menari!",
        "avatar-dance-b"=>"Oke, lihat nih, aku mau joget.",
        "avatar-hop-a"=>"Hop! Aku coba lompat.",
        "avatar-hop-b"=>"Siap, satu lompatan!",
        "avatar-face-a"=>"Hehe, aku coba ekspresinya.",
        "avatar-face-b"=>"Oke, lihat wajahku.",
        "avatar-motion-a"=>"Oke, lihat. Aku coba gerakannya.",
        "avatar-motion-b"=>"Oke, aku bergerak dulu.",
        "avatar-body-a"=>"Oke, aku kembali ke bentuk tubuhku.",
        "avatar-body-b"=>"Oke, balik ke mode Body.",
        "avatar-floating-a"=>"Oke, aku berubah jadi wajah saja.",
        "avatar-floating-b"=>"Aku coba kembali jadi wajah melayang.",
        "avatar-sequence-a"=>"Satu-satu, ya. Aku mulai sekarang.",
        "avatar-sequence-b"=>"Oke, mulai dari langkah pertama.",
        "avatar-mode-already"=>"Aku sudah berada di mode itu.",
        "avatar-control-off"=>"Kontrol avatarku mati. Nyalakan dulu di Settings.",
        "avatar-mode-blocked"=>"Mode sekarang nggak cocok buat aksi itu. Ganti mode avatar dulu.",
        "avatar-locked"=>"Gerakanku lagi dikunci. Buka kuncinya dulu.",
        "avatar-failed"=>"Yah, gagal. Aksi itu belum bisa kujalankan.",
        "avatar-release-a"=>"Oke, aku keluar dari jendela ini.",
        "avatar-release-b"=>"Lepas possession. Aku keluar dulu.",
        "avatar-reset"=>"Oke, ekspresi asli kupulihkan.",
        "avatar-busy"=>"Tunggu transisiku selesai. Aku belum bisa lompat ke aksi lain.",
        "avatar-dance-c"=>"Aku coba joget sebentar, ya.",
        "avatar-hop-c"=>"Oke, aku coba melompat.",
        "avatar-face-c"=>"Aku coba ekspresi itu, ya.",
        "avatar-motion-c"=>"Aku coba lakukan gerakan itu, ya.",
        "avatar-dance-cheerful"=>"Asyik, waktunya joget!",
       "avatar-hop-cheerful"=>"Ayo, aku coba lompat!",
       "avatar-face-cheerful"=>"Hehe, perhatikan wajahku!",
       "avatar-motion-cheerful"=>"Seru juga! Aku coba gerakannya.",
       "avatar-dance-focused"=>"Oke, fokus. Aku mulai joget.",
       "avatar-hop-focused"=>"Siap. Satu lompatan, jangan kedip.",
       "avatar-face-focused"=>"Oke, aku coba ekspresi itu.",
       "avatar-motion-focused"=>"Oke, kulakukan. Perhatikan.",
       "avatar-dance-sleepy"=>"Hmm, aku coba joget sebentar, ya.",
       "avatar-hop-sleepy"=>"Hmm, aku coba lompat, ya.",
       "avatar-face-sleepy"=>"Hmm, lihat ekspresiku, ya.",
       "avatar-motion-sleepy"=>"Oke, aku coba bergerak sebentar.",
        "window-focus"=>"Sudah, jendelanya sekarang aktif.",
        "pc-focus-success"=>"Nah, Notepad-nya sudah aktif.",
        "pc-focus-missing"=>"Notepad belum terbuka. Buka dulu, lalu coba lagi.",
        "pc-focus-choose"=>"Ada lebih dari satu jendela Notepad. Tentukan targetnya dulu.",
        "pc-action-cancelled"=>"Oke, aksi PC dibatalkan. Tidak ada perubahan.",
        "pc-action-failed"=>"Aku belum bisa memastikan aksi PC berhasil.",
        "living-start-a"=>"Hei, aku balik. Ada apa?",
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
        "living-chatter-tease"=>"Heh, kamu dari tadi serius banget. Santai sedikit, dong.",
        "living-chatter-observe"=>"Aku cuma duduk di sini, tapi suasananya tetap sibuk.",
        "living-chatter-prank"=>"Kalau aku pura-pura tidur, jangan percaya. Aku cuma lagi malas.",
        "living-chatter-smirk"=>"Hmm. Aku punya komentar, tapi nanti kamu protes.",
        "living-chatter-snack"=>"Ngomong-ngomong, ngemil sekarang kedengarannya ide bagus.",
        "living-chatter-bored"=>"Hadeh, sepi banget. Bahkan kipas laptop lebih ekspresif.",
        "living-chatter-yawn"=>"Huaaah... aku cuma ikut menguap, bukan ngantuk.",
        "living-chatter-quiet"=>"Aku di sini, kok. Nggak harus selalu ada topik.",
        "living-start-morning"=>"Pagi, choom. Sudah siap menghadapi hari ini?",
        "living-start-afternoon"=>"Hei, siang. Gimana, masih waras menghadapi hari ini?",
        "living-start-evening"=>"Sore. Akhirnya ada jeda juga, ya?",
        "living-start-night"=>"Malam. Belum mau menyerah sama hari ini?",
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
