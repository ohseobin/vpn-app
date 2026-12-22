package app.bluepine

import org.json.JSONArray
import org.json.JSONObject

private fun obj(vararg p: Pair<String, Any>) = JSONObject().apply { p.forEach { put(it.first, it.second) } }
private fun arr(vararg v: Any) = JSONArray().apply { v.forEach { put(it) } }

fun xrayConfig(login: JSONObject): String {
    val s = login.getJSONObject("server")
    val user = obj("id" to login.getString("uuid"), "encryption" to "none", "flow" to s.getString("flow"))
    val server = obj("address" to s.getString("address"), "port" to s.getInt("port"), "users" to arr(user))
    val reality = obj(
        "serverName" to s.getString("sni"), "publicKey" to s.getString("publicKey"),
        "shortId" to s.getString("shortId"), "fingerprint" to s.getString("fingerprint")
    )
    return obj(
        "log" to obj("loglevel" to "warning"),
        "inbounds" to arr(obj("tag" to "tun", "protocol" to "tun", "port" to 0, "settings" to obj("name" to "xray0", "MTU" to 1500))),
        "outbounds" to arr(obj(
            "protocol" to "vless",
            "settings" to obj("vnext" to arr(server)),
            "streamSettings" to obj("network" to "tcp", "security" to "reality", "realitySettings" to reality)
        ))
    ).toString()
}
