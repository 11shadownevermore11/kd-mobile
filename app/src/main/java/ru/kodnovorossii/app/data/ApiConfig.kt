package ru.kodnovorossii.app.data

import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import ru.kodnovorossii.app.BuildConfig

object ApiConfig {
    val defaultServer: String = normalize(BuildConfig.API_URL).orEmpty()

    fun normalize(input: String): String? {
        val value = input.trim().ifEmpty { return "" }
        val url = value.toHttpUrlOrNull() ?: return null
        if (url.scheme != "https" || url.port != 443 || url.encodedPath != "/" ||
            url.encodedUsername.isNotEmpty() || url.encodedPassword.isNotEmpty() ||
            url.query != null || url.fragment != null
        ) return null
        return url.toString().trimEnd('/')
    }

    fun url(server: String, path: String): String = server + "/" + path.trimStart('/')
}
