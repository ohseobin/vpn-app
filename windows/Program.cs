using System.Diagnostics;
using System.Net.Http.Json;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Text.Json.Nodes;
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

    readonly HttpClient http = new(new HttpClientHandler { UseProxy = false })
    { BaseAddress = new Uri("https://bluepine-note.duckdns.org:8443"), Timeout = TimeSpan.FromSeconds(20) };
    readonly TextBox user = new() { PlaceholderText = "ID", Width = 280 };
    readonly TextBox pass = new() { PlaceholderText = "Password", Width = 280, UseSystemPasswordChar = true };
    readonly Button button = new() { Text = "Log in and connect", Width = 280, Height = 40 };
    readonly Label status = new() { Text = "Not connected", AutoSize = true };
    readonly System.Windows.Forms.Timer timer = new() { Interval = 60000 };
    Process xray;
    string token;

    public MainForm()
    {
        Directory.CreateDirectory(Dir);
        SystemProxy.Restore(); // 이전에 비정상 종료된 경우 복구
        Text = "Bluepine";
        ClientSize = new Size(330, 270);
        AutoScaleMode = AutoScaleMode.Dpi;
        var box = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown, Padding = new Padding(20) };
        box.Controls.AddRange(new Control[] { user, pass, button, status,
            new Label { Text = "Server: Tokyo, Japan\nSingapore, US: coming soon", AutoSize = true } });
        Controls.Add(box);
        AcceptButton = button;
        button.Click += async (_, _) => { if (xray == null) await Connect(); else Disconnect("Not connected"); };
        timer.Tick += async (_, _) => await Check();
        FormClosing += (_, _) => Disconnect("Not connected");
        SystemEvents.SessionEnding += (_, _) => Disconnect("Not connected");
    }

    string DeviceId()
    {
        var file = Path.Combine(Dir, "device");
        if (!File.Exists(file)) File.WriteAllText(file, Guid.NewGuid().ToString());
        return File.ReadAllText(file).Trim();
    }

    async Task Connect()
    {
        button.Enabled = false;
        status.Text = "Checking...";
        try
        {
            var res = await http.PostAsJsonAsync("/api/login",
                new { username = user.Text.Trim(), password = pass.Text, device_id = DeviceId() });
            var json = JsonNode.Parse(await res.Content.ReadAsStringAsync());
            if (!res.IsSuccessStatusCode) throw new Exception(json?["detail"]?.ToString() ?? "Login failed");
            token = (string)json["token"];
            Start(json);
            SystemProxy.Enable("127.0.0.1:10809");
            pass.Clear();
            var until = DateTimeOffset.FromUnixTimeSeconds((long)json["expires"]).LocalDateTime;
            status.Text = $"Connected (Tokyo)\nExpires: {until:yyyy-MM-dd}";
            button.Text = "Disconnect";
            timer.Start();
        }
        catch (Exception e) { Disconnect("Connection failed: " + e.Message); }
        finally { button.Enabled = true; }
    }

    void Start(JsonNode login)
    {
        var s = login["server"];
        var config = new
        {
            log = new { loglevel = "warning" },
            inbounds = new[] { new { listen = "127.0.0.1", port = 10809, protocol = "http" } },
            outbounds = new[] { new {
                protocol = "vless",
                settings = new { vnext = new[] { new {
                    address = (string)s["address"], port = (int)s["port"],
                    users = new[] { new { id = (string)login["uuid"], encryption = "none", flow = (string)s["flow"] } } } } },
                streamSettings = new { network = "tcp", security = "reality", realitySettings = new {
                    serverName = (string)s["sni"], publicKey = (string)s["publicKey"],
                    shortId = (string)s["shortId"], fingerprint = (string)s["fingerprint"] } }
            } }
        };
        var info = new ProcessStartInfo(Path.Combine(AppContext.BaseDirectory, "xray.exe"), "run -c stdin:")
        { UseShellExecute = false, CreateNoWindow = true, RedirectStandardInput = true };
        var p = Process.Start(info);
        xray = p;
        p.StandardInput.Write(JsonSerializer.Serialize(config));
        p.StandardInput.Close();
        if (p.WaitForExit(1000)) throw new Exception("Xray did not start (check port 10809)");
        p.EnableRaisingEvents = true;
        p.Exited += (_, _) => { if (!IsDisposed) BeginInvoke(() => { if (xray == p) Disconnect("Connection lost"); }); };
    }

    async Task Check()
    {
        try
        {
            var req = new HttpRequestMessage(HttpMethod.Get, "/api/status");
            req.Headers.Add("Authorization", "Bearer " + token);
            var code = (int)(await http.SendAsync(req)).StatusCode;
            if (code is 401 or 403) Disconnect("Account not available");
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
        status.Text = reason;
        button.Text = "Log in and connect";
    }
}
