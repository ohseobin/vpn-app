using System.Text.Json.Nodes;

// 화면과 상관없는 설정 만들기. 안드로이드의 Config.kt와 같은 방식들이다.
public static class Core
{
    public static readonly (string Id, string Name)[] Places =
        { ("tokyo", "Japan"), ("sg", "Singapore"), ("us", "United States"), ("ie", "Ireland") };

    public static readonly (string Id, string En, string Ko)[] Protocols =
    {
        ("auto", "Best (auto)", "최강 (자동)"),
        ("pine", "Pinecone", "Pinecone"),
        ("xhttp", "XHTTP + REALITY", "XHTTP + REALITY"),
        ("frag", "REALITY + Fragment", "REALITY + Fragment"),
        ("ss", "Shadowsocks 2022", "Shadowsocks 2022"),
        ("hy2", "Hysteria2", "Hysteria2"),
        ("hyo", "Hysteria2 + Salamander", "Hysteria2 + Salamander"),
        ("hop", "Port Hopping", "Port Hopping"),
        ("cdn", "CDN (Japan only)", "CDN (일본만)"),
        ("reality", "VLESS + REALITY", "VLESS + REALITY"),
        ("wg", "WireGuard", "WireGuard"),
    };

    static string S(JsonNode n) => (string)n;
    static int I(JsonNode n) => (int)n;

    /** 고른 지역의 서버 정보로 바꾼다. 그 지역이 없으면 null. */
    public static JsonNode Located(JsonNode login, string place)
    {
        var copy = JsonNode.Parse(login.ToJsonString());
        if (place == "tokyo") return copy;
        var node = (login["nodes"] as JsonArray)?.FirstOrDefault(n => S(n["id"]) == place);
        if (node == null) return null;
        copy["server"] = JsonNode.Parse(node.ToJsonString());
        copy["ssUser"] = S(node["ssUser"]);
        if (copy["wg"] is JsonObject wg && node["wg"] is JsonNode nw)
        {
            wg["serverKey"] = S(nw["serverKey"]);
            wg["endpoint"] = S(nw["endpoint"]);
        }
        else ((JsonObject)copy).Remove("wg");
        return copy;
    }

    static JsonObject Reality(JsonNode s) => new()
    {
        ["serverName"] = S(s["sni"]), ["publicKey"] = S(s["publicKey"]),
        ["shortId"] = S(s["shortId"]), ["fingerprint"] = S(s["fingerprint"])
    };

    static JsonObject Vless(JsonNode login, string address, int port, string flow, JsonObject stream)
    {
        var settings = new JsonObject { ["address"] = address, ["port"] = port, ["id"] = S(login["uuid"]), ["encryption"] = "none" };
        if (!string.IsNullOrEmpty(flow)) settings["flow"] = flow;
        return new() { ["protocol"] = "vless", ["settings"] = settings, ["streamSettings"] = stream };
    }

    static JsonObject Fragment() => new()
    {
        ["tag"] = "frag", ["protocol"] = "freedom",
        ["settings"] = new JsonObject { ["fragment"] = new JsonObject { ["packets"] = "tlshello", ["length"] = "100-200", ["interval"] = "10-20" } }
    };

    /** 이 방식이 서버나 계정에 없으면 null. */
    public static string Config(JsonNode login, string protocol, int localPort)
    {
        var s = login["server"];
        var address = S(s["address"]);
        var outbounds = new JsonArray();
        switch (protocol)
        {
            case "reality":
            case "frag":
            {
                var stream = new JsonObject { ["network"] = "tcp", ["security"] = "reality", ["realitySettings"] = Reality(s) };
                if (protocol == "frag") stream["sockopt"] = new JsonObject { ["dialerProxy"] = "frag" };
                outbounds.Add(Vless(login, address, I(s["port"]), S(s["flow"]), stream));
                if (protocol == "frag") outbounds.Add(Fragment());
                break;
            }
            case "xhttp":
            case "pine":
            {
                if (s["xhttp"] is not JsonNode x) return null;
                var settings = new JsonObject { ["path"] = S(x["path"]) };
                var stream = new JsonObject { ["network"] = "xhttp", ["security"] = "reality", ["realitySettings"] = Reality(s), ["xhttpSettings"] = settings };
                if (protocol == "pine")
                {
                    settings["mode"] = "packet-up";
                    settings["extra"] = new JsonObject { ["xPaddingBytes"] = "400-900" };
                    stream["sockopt"] = new JsonObject { ["dialerProxy"] = "frag" };
                }
                outbounds.Add(Vless(login, address, I(x["port"]), null, stream));
                if (protocol == "pine") outbounds.Add(Fragment());
                break;
            }
            case "cdn":
            {
                if (s["cdn"] is not JsonNode c) return null;
                var host = S(c["host"]);
                var stream = new JsonObject
                {
                    ["network"] = "xhttp", ["security"] = "tls",
                    ["tlsSettings"] = new JsonObject { ["serverName"] = host, ["alpn"] = new JsonArray("h2"), ["fingerprint"] = "chrome" },
                    ["xhttpSettings"] = new JsonObject { ["path"] = S(c["path"]), ["host"] = host, ["mode"] = "packet-up" }
                };
                outbounds.Add(Vless(login, host, I(c["port"]), null, stream));
                break;
            }
            case "ss":
            {
                if (s["ss"] is not JsonNode x || string.IsNullOrEmpty(S(login["ssUser"]))) return null;
                outbounds.Add(new JsonObject
                {
                    ["protocol"] = "shadowsocks",
                    ["settings"] = new JsonObject
                    {
                        ["address"] = address, ["port"] = I(x["port"]), ["method"] = S(x["method"]),
                        ["password"] = S(x["password"]) + ":" + S(login["ssUser"])
                    }
                });
                break;
            }
            case "hy2":
            case "hyo":
            case "hop":
            {
                var obfs = protocol != "hy2";
                if (s[obfs ? "hyobfs" : "hysteria"] is not JsonNode h) return null;
                var tls = new JsonObject { ["serverName"] = S(h["sni"]), ["alpn"] = new JsonArray("h3") };
                if (h["pin"] != null) tls["pinnedPeerCertSha256"] = S(h["pin"]);
                var stream = new JsonObject
                {
                    ["network"] = "hysteria", ["security"] = "tls", ["tlsSettings"] = tls,
                    ["hysteriaSettings"] = new JsonObject { ["version"] = 2, ["auth"] = S(login["uuid"]) }
                };
                JsonObject mask = null;
                if (obfs)
                {
                    mask = new JsonObject
                    {
                        ["udp"] = new JsonArray(new JsonObject { ["type"] = "salamander", ["settings"] = new JsonObject { ["password"] = S(h["password"]) } })
                    };
                }
                if (protocol == "hop")
                {
                    if (string.IsNullOrEmpty(S(h["hop"]))) return null;
                    mask ??= new JsonObject();
                    mask["quicParams"] = new JsonObject { ["udpHop"] = new JsonObject { ["ports"] = S(h["hop"]), ["interval"] = 10 } };
                }
                if (mask != null) stream["finalmask"] = mask;
                outbounds.Add(new JsonObject
                {
                    ["protocol"] = "hysteria",
                    ["settings"] = new JsonObject { ["version"] = 2, ["address"] = address, ["port"] = I(h["port"]) },
                    ["streamSettings"] = stream
                });
                break;
            }
            case "wg":
            {
                if (login["wg"] is not JsonNode w) return null;
                outbounds.Add(new JsonObject
                {
                    ["protocol"] = "wireguard",
                    ["settings"] = new JsonObject
                    {
                        ["secretKey"] = S(w["privateKey"]),
                        ["address"] = new JsonArray(S(w["address"])),
                        ["peers"] = new JsonArray(new JsonObject { ["publicKey"] = S(w["serverKey"]), ["endpoint"] = S(w["endpoint"]), ["keepAlive"] = 25 }),
                        ["mtu"] = 1280,
                        ["domainStrategy"] = "ForceIPv4"
                    }
                });
                break;
            }
            default: return null;
        }
        return new JsonObject
        {
            ["log"] = new JsonObject { ["loglevel"] = "warning" },
            ["inbounds"] = new JsonArray(new JsonObject { ["listen"] = "127.0.0.1", ["port"] = localPort, ["protocol"] = "http" }),
            ["outbounds"] = outbounds
        }.ToJsonString();
    }
}
