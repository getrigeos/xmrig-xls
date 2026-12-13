/* XMRig
 * Copyright (c) 2018      Lee Clagett <https://github.com/vtnerd>
 * Copyright (c) 2018-2026 SChernykh   <https://github.com/SChernykh>
 * Copyright (c) 2016-2026 XMRig       <https://github.com/xmrig>, <support@xmrig.com>
 *
 *   This program is free software: you can redistribute it and/or modify
 *   it under the terms of the GNU General Public License as published by
 *   the Free Software Foundation, either version 3 of the License, or
 *   (at your option) any later version.
 *
 *   This program is distributed in the hope that it will be useful,
 *   but WITHOUT ANY WARRANTY; without even the implied warranty of
 *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
 *   GNU General Public License for more details.
 *
 *   You should have received a copy of the GNU General Public License
 *   along with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "base/net/stratum/Tls.h"
#include "base/io/log/Log.h"
#include "base/net/stratum/Client.h"
#include "base/tools/Cvt.h"


#ifdef _MSC_VER
#   define strncasecmp(x,y,z) _strnicmp(x,y,z)
#endif


#include <cassert>
#include <openssl/ssl.h>
#include <openssl/err.h>
#include <openssl/x509v3.h>
#include <cstdlib>
#include <initializer_list>


namespace {

bool loadSystemRoots(SSL_CTX *ctx)
{
    // Honor a configured CA bundle, including private PKI installations.
    const char *file = std::getenv("SSL_CERT_FILE");
    if (file && *file) {
        return SSL_CTX_load_verify_locations(ctx, file, nullptr) == 1;
    }

#   ifdef _WIN32
#   if OPENSSL_VERSION_NUMBER >= 0x30200000L && !defined(LIBRESSL_VERSION_NUMBER)
    return SSL_CTX_load_verify_store(ctx, "org.openssl.winstore:") == 1;
#   else
    return SSL_CTX_set_default_verify_paths(ctx) == 1;
#   endif
#   else
    // Static OpenSSL builds can have a different compiled-in prefix from the OS.
    for (const char *path : { "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/cert.pem" }) {
        if (SSL_CTX_load_verify_locations(ctx, path, nullptr) == 1) {
            return true;
        }
        ERR_clear_error();
    }

    return SSL_CTX_set_default_verify_paths(ctx) == 1;
#   endif
}

} // namespace


xmrig::Client::Tls::Tls(Client *client) :
    m_client(client)
{
    m_ctx = SSL_CTX_new(SSLv23_method());
    assert(m_ctx != nullptr);

    if (!m_ctx) {
        return;
    }

    m_write = BIO_new(BIO_s_mem());
    m_read  = BIO_new(BIO_s_mem());
    SSL_CTX_set_options(m_ctx, SSL_OP_NO_SSLv2 | SSL_OP_NO_SSLv3);
}


xmrig::Client::Tls::~Tls()
{
    if (m_ctx) {
        SSL_CTX_free(m_ctx);
    }

    if (m_ssl) {
        SSL_free(m_ssl);
    }
    else {
        BIO_free(m_read);
        BIO_free(m_write);
    }
}


bool xmrig::Client::Tls::handshake(const char *servername, bool verifyPeer)
{
    if (!m_ctx || !m_read || !m_write) {
        return false;
    }

    if (verifyPeer) {
        if (!servername || !*servername || !loadSystemRoots(m_ctx)) {
            LOG_ERR("[%s] cannot load trusted CA certificates for XLS", m_client->url());
            return false;
        }
        SSL_CTX_set_verify(m_ctx, SSL_VERIFY_PEER, nullptr);
    }

    m_ssl = SSL_new(m_ctx);
    if (!m_ssl) {
        return false;
    }
    SSL_set_bio(m_ssl, m_read, m_write);

    if (servername && SSL_set_tlsext_host_name(m_ssl, servername) != 1) {
        return false;
    }
    if (verifyPeer) {
        SSL_set_hostflags(m_ssl, X509_CHECK_FLAG_NO_PARTIAL_WILDCARDS);
        if (SSL_set1_host(m_ssl, servername) != 1) {
            return false;
        }
    }

    SSL_set_connect_state(m_ssl);
    ERR_clear_error();
    const int rc = SSL_do_handshake(m_ssl);
    if (rc != 1 && SSL_get_error(m_ssl, rc) != SSL_ERROR_WANT_READ) {
        return false;
    }

    return send();
}


bool xmrig::Client::Tls::send(const char *data, size_t size)
{
    SSL_write(m_ssl, data, size);

    return send();
}


const char *xmrig::Client::Tls::fingerprint() const
{
    return m_ready ? m_fingerprint : nullptr;
}


const char *xmrig::Client::Tls::version() const
{
    return m_ready ? SSL_get_version(m_ssl) : nullptr;
}


void xmrig::Client::Tls::read(const char *data, size_t size)
{
    BIO_write(m_read, data, size);

    if (!SSL_is_init_finished(m_ssl)) {
        ERR_clear_error();
        const int rc = SSL_connect(m_ssl);

        if (rc < 0 && SSL_get_error(m_ssl, rc) == SSL_ERROR_WANT_READ) {
            send();
        } else if (rc == 1) {
#           if OPENSSL_VERSION_NUMBER < 0x30000000L || defined(LIBRESSL_VERSION_NUMBER)
            X509 *cert = SSL_get_peer_certificate(m_ssl);
#           else
            X509 *cert = SSL_get1_peer_certificate(m_ssl);
#           endif
            if (!verify(cert)) {
                X509_free(cert);
                m_client->close();

                return;
            }

            X509_free(cert);
            m_ready = true;
            m_client->login();
        }
        else {
            const long reason = SSL_get_verify_result(m_ssl);
            LOG_ERR("[%s] TLS handshake failed: %s", m_client->url(),
                    reason == X509_V_OK ? "connection closed or protocol error" : X509_verify_cert_error_string(reason));
            m_client->close();
        }

        return;
    }

    static char buf[16384]{};
    int bytes_read = 0;

    while ((bytes_read = SSL_read(m_ssl, buf, sizeof(buf))) > 0) {
        m_client->m_reader.parse(buf, static_cast<size_t>(bytes_read));
    }
}


bool xmrig::Client::Tls::send()
{
    return m_client->send(m_write);
}


bool xmrig::Client::Tls::verify(X509 *cert)
{
    if (cert == nullptr) {
        LOG_ERR("[%s] Failed to get server certificate", m_client->url());

        return false;
    }

    if (!verifyFingerprint(cert)) {
        LOG_ERR("[%s] Failed to verify server certificate fingerprint", m_client->url());

        const char *fingerprint = m_client->m_pool.fingerprint();
        if (strlen(m_fingerprint) == 64 && fingerprint != nullptr) {
            LOG_ERR("\"%s\" was given", m_fingerprint);
            LOG_ERR("\"%s\" was configured", fingerprint);
        }

        return false;
    }

    return true;
}


bool xmrig::Client::Tls::verifyFingerprint(X509 *cert)
{
    const EVP_MD *digest = EVP_get_digestbyname("sha256");
    if (digest == nullptr) {
        return false;
    }

    unsigned char md[EVP_MAX_MD_SIZE];
    unsigned int dlen = 0;

    if (X509_digest(cert, digest, md, &dlen) != 1) {
        return false;
    }

    Cvt::toHex(m_fingerprint, sizeof(m_fingerprint), md, 32);
    const char *fingerprint = m_client->m_pool.fingerprint();

    return fingerprint == nullptr || strncasecmp(m_fingerprint, fingerprint, 64) == 0;
}
