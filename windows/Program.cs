using System.Diagnostics;
using System.Net.Http.Json;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Security.Cryptography;
using Microsoft.Win32;

static class Program
{
    [STAThread]
    static void Main()
    {
        using var one = new Mutex(true, "Bluepine.Single", out bool first);
        if (!first) { MessageBox.Show("Already running."); return; }
        ApplicationConfiguration.Initialize();
        Application.Run(new MainForm());
    }
}

// Windows 시스템 프록시를 켜고, 끝나면 원래 값으로 되돌린다.
static class SystemProxy
{
    const string Key = @"Software\Microsoft\Windows\CurrentVersion\Internet Settings";
    static string Backup => Path.Combine(MainForm.Dir, "proxy-backup.json");

    [DllImport("wininet.dll")]
    static extern bool InternetSetOption(IntPtr h, int option, IntPtr buffer, int length);

    static void Notify()
    {
        InternetSetOption(IntPtr.Zero, 39, IntPtr.Zero, 0);
        InternetSetOption(IntPtr.Zero, 37, IntPtr.Zero, 0);
    }

    public static void Enable(string server)
    {
        using var k = Registry.CurrentUser.OpenSubKey(Key, true);
        if (!File.Exists(Backup))
            File.WriteAllText(Backup, JsonSerializer.Serialize(new Saved(
                (int)k.GetValue("ProxyEnable", 0),
                k.GetValue("ProxyServer") as string,
                k.GetValue("ProxyOverride") as string)));
        k.SetValue("ProxyServer", server);
        k.SetValue("ProxyOverride", "<local>;bluepine-note.duckdns.org");
        k.SetValue("ProxyEnable", 1);
        Notify();
    }

    public static void Restore()
    {
        if (!File.Exists(Backup)) return;
        var s = JsonSerializer.Deserialize<Saved>(File.ReadAllText(Backup));
        using var k = Registry.CurrentUser.OpenSubKey(Key, true);
        k.SetValue("ProxyEnable", s.Enable);
        if (s.Server != null) k.SetValue("ProxyServer", s.Server); else k.DeleteValue("ProxyServer", false);
        if (s.Override != null) k.SetValue("ProxyOverride", s.Override); else k.DeleteValue("ProxyOverride", false);
        File.Delete(Backup);
        Notify();
    }

    record Saved(int Enable, string Server, string Override);
}

class MainForm : Form
{
    public static readonly string Dir = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Bluepine");

    const int Port = 10809;
    static readonly Color Bg = ColorTranslator.FromHtml("#FFF7F0"), CardColor = ColorTranslator.FromHtml("#FFFFFF"),
        TextColor = ColorTranslator.FromHtml("#4A3228"), Sub = ColorTranslator.FromHtml("#A0867A"),
        Blue = ColorTranslator.FromHtml("#FF7E9D"), Green = ColorTranslator.FromHtml("#2FB891");

    readonly HttpClient http = new(new HttpClientHandler { UseProxy = false })
    { BaseAddress = new Uri("https://bluepine-note.duckdns.org:8443"), Timeout = TimeSpan.FromSeconds(20) };
    readonly TextBox user = new() { PlaceholderText = "ID" };
    readonly TextBox pass = new() { PlaceholderText = "Password", UseSystemPasswordChar = true };
    readonly CheckBox remember = new() { Checked = true, AutoSize = true };
    readonly ComboBox places = new() { DropDownStyle = ComboBoxStyle.DropDownList };
    readonly ComboBox protocols = new() { DropDownStyle = ComboBoxStyle.DropDownList };
    readonly Button button = new() { FlatStyle = FlatStyle.Flat, Height = 52 };
    readonly Label status = new() { Height = 70, TextAlign = ContentAlignment.MiddleCenter };
    readonly Label serverLabel = new() { AutoSize = true }, protocolLabel = new() { AutoSize = true };
    readonly LinkLabel language = new() { AutoSize = true };
    readonly System.Windows.Forms.Timer timer = new() { Interval = 60000 };
    Process xray;
    string token;
    bool korean, busy;

    // 서버가 보내는 메시지를 고른 언어로 바꾼다.
    string ServerText(string m) => !korean ? (m == "다시 로그인하세요." ? "Please log in again." : m) : m switch
    {
        "Wrong ID or password." => "ID 또는 비밀번호가 맞지 않습니다.",
        "Account suspended." => "정지된 계정입니다.",
        "Subscription expired." => "이용 기간이 끝났습니다.",
        "Too many attempts. Try again in 10 minutes." => "시도가 너무 많습니다. 10분 뒤에 다시 하세요.",
        "This device already used a free trial." => "이 기기는 이미 무료 체험을 사용했습니다.",
        "Login failed" => "로그인하지 못했습니다",
        _ => m
    };

    static string Saved => Path.Combine(Dir, "login.bin");
    string T(string en, string ko) => korean ? ko : en;

    public MainForm()
    {
        Directory.CreateDirectory(Dir);
        SystemProxy.Restore(); // 이전에 비정상 종료된 경우 복구
        KillLeftovers();
        korean = File.Exists(Path.Combine(Dir, "korean"));
        Text = "Bluepine";
        ClientSize = new Size(340, 500);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        AutoScaleMode = AutoScaleMode.Dpi;
        BackColor = Bg;
        ForeColor = TextColor;
        Font = new Font("Segoe UI", 10);

        var box = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown, WrapContents = false, Padding = new Padding(28, 16, 28, 8) };
        var title = new Label { Text = "Bluepine", Font = new Font("Segoe UI", 20, FontStyle.Bold), AutoSize = true };
        foreach (var c in new Control[] { user, pass, places, protocols })
        {
            c.Width = 280; c.BackColor = CardColor; c.ForeColor = TextColor;
        }
        button.Width = status.Width = 280;
        button.BackColor = Blue;
        button.ForeColor = Color.White;
        button.FlatAppearance.BorderSize = 0;
        button.Font = new Font("Segoe UI", 12, FontStyle.Bold);
        serverLabel.ForeColor = protocolLabel.ForeColor = Sub;
        language.LinkColor = Blue;
        box.Controls.AddRange(new Control[] { title, user, pass, remember, serverLabel, places, protocolLabel, protocols, button, status, language });
        Controls.Add(box);
        AcceptButton = button;

        Fill();
        LoadLogin();
        button.Click += async (_, _) => { if (xray == null) await Connect(); else Disconnect(null); };
        language.Click += (_, _) =>
        {
            korean = !korean;
            var flag = Path.Combine(Dir, "korean");
            if (korean) File.WriteAllText(flag, ""); else File.Delete(flag);
            Fill();
        };
        timer.Tick += async (_, _) => await Check();
        FormClosing += (_, _) => Disconnect(null);
        Shown += async (_, _) => await Update();
        SystemEvents.SessionEnding += (_, _) => Disconnect(null);
    }

    // 새 버전이 있으면 받아서, 앱이 닫힌 뒤 파일을 덮어쓰고 다시 켠다.
    async Task Update()
    {
        try
        {
            var all = JsonNode.Parse(await http.GetStringAsync("/api/version"));
            var info = all?["windows"];
            if (info == null) return;
            var mine = typeof(Program).Assembly.GetName().Version?.Build ?? 0;
            if ((int)info["version"] <= mine) return;
            if (MessageBox.Show(T("A new version is available. Update now?", "새 버전이 나왔어요. 업데이트할까요?"), "Bluepine",
                    MessageBoxButtons.YesNo) != DialogResult.Yes) return;
            Say(T("Downloading update…", "업데이트 받는 중…"), Sub);
            button.Enabled = false;
            var work = Path.Combine(Dir, "update");
            if (Directory.Exists(work)) Directory.Delete(work, true);
            Directory.CreateDirectory(work);
            var zip = Path.Combine(work, "app.zip");
            using (var big = new HttpClient(new HttpClientHandler { UseProxy = false }) { Timeout = TimeSpan.FromMinutes(10) })
            using (var from = await big.GetStreamAsync(new Uri(http.BaseAddress, "/download/bluepine-windows.zip")))
            using (var to = File.Create(zip)) await from.CopyToAsync(to);
            using (var check = File.OpenRead(zip))
                if (!Convert.ToHexString(SHA256.HashData(check)).Equals((string)info["sha256"], StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException();
            var fresh = Path.Combine(work, "files");
            System.IO.Compression.ZipFile.ExtractToDirectory(zip, fresh);
            var script = Path.Combine(work, "update.cmd");
            var target = AppContext.BaseDirectory.TrimEnd('\\');
            File.WriteAllText(script, "@echo off\r\nchcp 65001 >nul\r\n" +
                ":wait\r\ntimeout /t 1 /nobreak >nul\r\n" +
                $"tasklist /fi \"PID eq {Environment.ProcessId}\" | find \"{Environment.ProcessId}\" >nul && goto wait\r\n" +
                $"xcopy /y /e /q \"{fresh}\\*\" \"{target}\\\" >nul\r\n" +
                $"start \"\" \"{Environment.ProcessPath}\"\r\n");
            Process.Start(new ProcessStartInfo("cmd.exe", $"/c \"{script}\"") { CreateNoWindow = true, UseShellExecute = false });
            Close();
        }
        catch
        {
            button.Enabled = true;
        }
    }

    // 언어에 따라 글자를 채운다. 고른 항목은 그대로 둔다.
    void Fill()
    {
        int place = Math.Max(0, places.SelectedIndex), protocol = Math.Max(0, protocols.SelectedIndex);
        places.Items.Clear();
        places.Items.AddRange(Core.Places.Select(p => (object)(p.Id switch { "tokyo" => T("Japan", "일본"), "sg" => T("Singapore", "싱가포르"), "ie" => T("Ireland", "아일랜드"), _ => T("United States", "미국") })).ToArray());
        protocols.Items.Clear();
        protocols.Items.AddRange(Core.Protocols.Select(p => (object)T(p.En, p.Ko)).ToArray());
        places.SelectedIndex = place;
        protocols.SelectedIndex = protocol;
        serverLabel.Text = T("Server", "서버");
        protocolLabel.Text = T("Protocol", "프로토콜");
        remember.Text = T("Remember ID and password", "아이디·비밀번호 기억");
        language.Text = T("한국어로 보기", "View in English");
        button.Text = xray == null ? T("Connect", "연결") : T("Disconnect", "연결 해제");
        if (xray == null) Say(T("Not protected", "보호되지 않음"), TextColor);
    }

    void Say(string text, Color color) { status.Text = text; status.ForeColor = color; }

    void Lock(bool locked)
    {
        foreach (var c in new Control[] { user, pass, remember, places, protocols, language }) c.Enabled = !locked;
    }

    // 비밀번호는 이 Windows 사용자만 풀 수 있게 암호화해서 저장한다.
    void LoadLogin()
    {
        try
        {
            var bytes = ProtectedData.Unprotect(File.ReadAllBytes(Saved), null, DataProtectionScope.CurrentUser);
            var j = JsonNode.Parse(bytes);
            user.Text = (string)j["user"];
            pass.Text = (string)j["pass"];
        }
        catch { }
    }

    void SaveLogin()
    {
        if (!remember.Checked) { File.Delete(Saved); return; }
        var bytes = JsonSerializer.SerializeToUtf8Bytes(new { user = user.Text.Trim(), pass = pass.Text });
        File.WriteAllBytes(Saved, ProtectedData.Protect(bytes, null, DataProtectionScope.CurrentUser));
    }

    string DeviceId()
    {
        // 앱을 지웠다 깔아도 같은 값: 윈도우 설치 고유값 (서버에는 해시만 남는다)
        using (var root = Microsoft.Win32.RegistryKey.OpenBaseKey(Microsoft.Win32.RegistryHive.LocalMachine, Microsoft.Win32.RegistryView.Registry64))
        using (var key = root.OpenSubKey(@"SOFTWARE\Microsoft\Cryptography"))
            if (key?.GetValue("MachineGuid") is string guid && guid.Length >= 8) return guid;
        var file = Path.Combine(Dir, "device");
        if (!File.Exists(file)) File.WriteAllText(file, Guid.NewGuid().ToString());
        return File.ReadAllText(file).Trim();
    }

    static string XrayPath => Path.Combine(AppContext.BaseDirectory, "xray.exe");

    static void KillLeftovers()
    {
        foreach (var p in Process.GetProcessesByName("xray"))
            try { if (string.Equals(p.MainModule.FileName, XrayPath, StringComparison.OrdinalIgnoreCase)) p.Kill(); } catch { }
    }

    static Process Run(string config)
    {
        var info = new ProcessStartInfo(XrayPath, "run -c stdin:")
        { UseShellExecute = false, CreateNoWindow = true, RedirectStandardInput = true };
        var p = Process.Start(info);
        p.StandardInput.Write(config);
        p.StandardInput.Close();
        return p;
    }

    // 잠깐 켜 보고 응답 시간을 잰다. 안 되면 long.MaxValue.
    static async Task<long> Measure(string config, int port)
    {
        Process p = null;
        try
        {
            p = Run(config);
            await Task.Delay(700);
            if (p.HasExited) return long.MaxValue;
            using var client = new HttpClient(new HttpClientHandler { Proxy = new System.Net.WebProxy($"http://127.0.0.1:{port}") })
            { Timeout = TimeSpan.FromSeconds(8) };
            var watch = Stopwatch.StartNew();
            var res = await client.GetAsync("https://www.gstatic.com/generate_204");
            return res.IsSuccessStatusCode ? watch.ElapsedMilliseconds : long.MaxValue;
        }
        catch { return long.MaxValue; }
        finally { try { p?.Kill(); } catch { } }
    }

    async Task Connect()
    {
        if (busy) return;
        busy = true;
        button.Enabled = false;
        Lock(true);
        Say(T("Checking...", "확인 중..."), TextColor);
        try
        {
            var res = await http.PostAsJsonAsync("/api/login",
                new { username = user.Text.Trim(), password = pass.Text, device_id = DeviceId(), device_name = "Windows PC" });
            var json = JsonNode.Parse(await res.Content.ReadAsStringAsync());
            if (!res.IsSuccessStatusCode) throw new Exception(ServerText(json?["detail"]?.ToString() ?? "Login failed"));
            token = (string)json["token"];
            SaveLogin();

            var login = Core.Located(json, Core.Places[places.SelectedIndex].Id)
                ?? throw new Exception(T("This server is not available yet", "이 서버는 아직 사용할 수 없습니다"));
            var id = Core.Protocols[protocols.SelectedIndex].Id;
            var name = protocols.Text;
            if (id == "auto")
            {
                Say(T("Finding the fastest route...", "가장 빠른 길 찾는 중..."), TextColor);
                var ids = Core.Protocols.Select(p => p.Id).Where(p => p != "auto" && Core.Config(login, p, Port) != null).ToArray();
                var times = await Task.WhenAll(ids.Select((p, i) => Measure(Core.Config(login, p, 10820 + i), 10820 + i)));
                var best = Enumerable.Range(0, ids.Length).OrderBy(i => times[i]).First();
                if (times[best] == long.MaxValue) throw new Exception(T("No route works on this network", "이 인터넷에서는 연결되는 방식이 없습니다"));
                id = ids[best];
                name = Core.Protocols.First(p => p.Id == id).En;
            }
            var config = Core.Config(login, id, Port)
                ?? throw new Exception(T("Not available on this server yet", "이 서버에서는 아직 사용할 수 없습니다"));
            var p = Run(config);
            xray = p;
            if (p.WaitForExit(1000)) throw new Exception("Xray did not start (check port 10809)");
            p.EnableRaisingEvents = true;
            p.Exited += (_, _) => { if (!IsDisposed) BeginInvoke(() => { if (xray == p) Disconnect(T("Connection lost", "연결이 끊겼습니다")); }); };
            SystemProxy.Enable($"127.0.0.1:{Port}");
            var until = DateTimeOffset.FromUnixTimeSeconds((long)json["expires"]).LocalDateTime;
            Say($"{T("Connected", "연결됨")} · {places.Text}\n{name}\n{T("Expires", "만료일")}: {until:yyyy-MM-dd}", Green);
            button.Text = T("Disconnect", "연결 해제");
            timer.Start();
        }
        catch (Exception e) { Disconnect(T("Connection failed: ", "연결 실패: ") + e.Message); }
        finally { button.Enabled = true; busy = false; }
    }

    async Task Check()
    {
        try
        {
            var req = new HttpRequestMessage(HttpMethod.Get, "/api/status");
            req.Headers.Add("Authorization", "Bearer " + token);
            var code = (int)(await http.SendAsync(req)).StatusCode;
            if (code is 401 or 403) Disconnect(T("Account not available", "사용할 수 없는 계정입니다"));
        }
        catch { }
    }

    void Disconnect(string reason)
    {
        timer.Stop();
        SystemProxy.Restore();
        var p = xray;
        xray = null;
        try { p?.Kill(); } catch { }
        Lock(false);
        Say(reason ?? T("Not protected", "보호되지 않음"), TextColor);
        button.Text = T("Connect", "연결");
    }
}
