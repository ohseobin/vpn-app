package app.bluepine

import org.json.JSONArray
import org.json.JSONObject

private fun obj(vararg p: Pair<String, Any>) = JSONObject().apply { p.forEach { put(it.first, it.second) } }
private fun arr(vararg v: Any) = JSONArray().apply { v.forEach { put(it) } }

private fun full(vararg outbounds: JSONObject) = obj(
    "log" to obj("loglevel" to "warning"),
    "inbounds" to arr(obj("tag" to "tun", "protocol" to "tun", "port" to 0, "settings" to obj("name" to "xray0", "MTU" to 1500))),
    "outbounds" to arr(*outbounds)
).toString()

/** 서버에 없으면 null. obfs면 Salamander 난독화를 씌운 입구를 쓴다. */
fun hysteriaConfig(login: JSONObject, obfs: Boolean = false, hop: Boolean = false): String? {
    val s = login.getJSONObject("server")
    val h = s.optJSONObject(if (obfs) "hyobfs" else "hysteria") ?: return null
    val tls = obj("serverName" to h.getString("sni"), "alpn" to arr("h3"))
    if (h.has("pin")) tls.put("pinnedPeerCertSha256", h.getString("pin"))
    val stream = obj(
        "network" to "hysteria", "security" to "tls", "tlsSettings" to tls,
        "hysteriaSettings" to obj("version" to 2, "auth" to login.getString("uuid"))
    )
    if (obfs) stream.put("finalmask", obj("udp" to arr(obj("type" to "salamander", "settings" to obj("password" to h.getString("password"))))))
    if (hop) {
        val ports = h.optString("hop")
        if (ports.isEmpty()) return null
        val mask = stream.optJSONObject("finalmask") ?: obj().also { stream.put("finalmask", it) }
        mask.put("quicParams", obj("udpHop" to obj("ports" to ports, "interval" to 10)))
    }
    return full(obj(
        "protocol" to "hysteria",
        "settings" to obj("version" to 2, "address" to s.getString("address"), "port" to h.getInt("port")),
        "streamSettings" to stream
    ))
}

private fun reality(s: JSONObject) = obj(
    "serverName" to s.getString("sni"), "publicKey" to s.getString("publicKey"),
    "shortId" to s.getString("shortId"), "fingerprint" to fingerprint()
)

/** 브라우저 지문을 일주일마다 바꾼다. */
private fun fingerprint() = listOf("chrome", "firefox", "safari")[((System.currentTimeMillis() / 604_800_000L) % 3).toInt()]

/** TLS 첫 인사를 잘게 나눠 보내는 출구. 다른 출구가 dialerProxy로 거쳐 간다. */
private fun fragment() = obj(
    "tag" to "frag", "protocol" to "freedom",
    "settings" to obj("fragment" to obj("packets" to "tlshello", "length" to "100-200", "interval" to "10-20"))
)

private fun vless(login: JSONObject, port: Int, flow: String?, stream: JSONObject) = obj(
    "protocol" to "vless",
    "settings" to obj(
        "address" to login.getJSONObject("server").getString("address"), "port" to port,
        "id" to login.getString("uuid"), "encryption" to "none"
    ).apply { if (flow != null) put("flow", flow) },
    "streamSettings" to stream
)

fun xrayConfig(login: JSONObject, split: Boolean = false): String {
    val s = login.getJSONObject("server")
    val stream = obj("network" to "tcp", "security" to "reality", "realitySettings" to reality(s))
    if (split) stream.put("sockopt", obj("dialerProxy" to "frag"))
    val out = vless(login, s.getInt("port"), s.getString("flow"), stream)
    return if (split) full(out, fragment()) else full(out)
}

/** XHTTP+REALITY. pinecone이면 조각내기와 긴 패딩을 더한 자체 방식. 서버에 없으면 null. */
fun xhttpConfig(login: JSONObject, pinecone: Boolean = false): String? {
    val s = login.getJSONObject("server")
    val x = s.optJSONObject("xhttp") ?: return null
    val settings = obj("path" to x.getString("path"))
    val stream = obj("network" to "xhttp", "security" to "reality", "realitySettings" to reality(s), "xhttpSettings" to settings)
    if (pinecone) {
        settings.put("mode", "packet-up").put("extra", obj("xPaddingBytes" to "400-900"))
        stream.put("sockopt", obj("dialerProxy" to "frag"))
    }
    val out = vless(login, x.getInt("port"), null, stream)
    return if (pinecone) full(out, fragment()) else full(out)
}

/** Cloudflare를 거치는 XHTTP+TLS. 서버 IP가 차단돼도 이어진다. 도쿄에만 있고 없으면 null. */
fun cdnConfig(login: JSONObject): String? {
    val x = login.getJSONObject("server").optJSONObject("cdn") ?: return null
    val host = x.getString("host")
    return full(obj(
        "protocol" to "vless",
        "settings" to obj("address" to host, "port" to x.getInt("port"), "id" to login.getString("uuid"), "encryption" to "none"),
        "streamSettings" to obj(
            "network" to "xhttp", "security" to "tls",
            "tlsSettings" to obj("serverName" to host, "alpn" to arr("h2"), "fingerprint" to "chrome"),
            "xhttpSettings" to obj("path" to x.getString("path"), "host" to host, "mode" to "packet-up")
        )
    ))
}

/** Shadowsocks 2022. 서버에 없으면 null. */
fun ssConfig(login: JSONObject): String? {
    val s = login.getJSONObject("server")
    val x = s.optJSONObject("ss") ?: return null
    val user = login.optString("ssUser")
    if (user.isEmpty() || user == "null") return null
    return full(obj(
        "protocol" to "shadowsocks",
        "settings" to obj("address" to s.getString("address"), "port" to x.getInt("port"),
            "method" to x.getString("method"), "password" to x.getString("password") + ":" + user)
    ))
}

/** 고른 지역에 맞게 로그인 정보를 바꾼다. 목록에 없으면 도쿄. */
fun located(login: JSONObject, location: String): JSONObject {
    val nodes = login.optJSONArray("nodes") ?: return login
    val n = (0 until nodes.length()).map { nodes.getJSONObject(it) }.firstOrNull { it.getString("id") == location } ?: return login
    val out = JSONObject(login.toString()).put("server", n)
    out.put("ssUser", n.optString("ssUser"))
    val a = login.optJSONObject("awg")
    val na = n.optJSONObject("awg")
    if (a != null && na != null) out.put("awg", obj(
        "privateKey" to a.getString("privateKey"), "address" to a.getString("address"),
        "serverKey" to na.getString("serverKey"), "endpoint" to na.getString("endpoint"), "params" to na.getJSONObject("params")
    )) else out.remove("awg")
    val w = login.optJSONObject("wg")
    val nw = n.optJSONObject("wg")
    if (w != null && nw != null) out.put("wg", obj(
        "privateKey" to w.getString("privateKey"), "address" to w.getString("address"),
        "serverKey" to nw.getString("serverKey"), "endpoint" to nw.getString("endpoint")
    )) else out.remove("wg")
    return out
}
