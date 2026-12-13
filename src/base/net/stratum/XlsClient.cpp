// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 InnovLab

#include "3rdparty/rapidjson/document.h"
#include "base/net/stratum/Client.h"
#include "base/io/json/Json.h"
#include "base/io/json/JsonRequest.h"
#include "base/io/log/Log.h"
#include "base/kernel/interfaces/IClientListener.h"
#include "base/tools/Chrono.h"
#include "base/tools/Cvt.h"
#include "net/JobResult.h"
#include "version.h"

#include <cinttypes>
#include <cstdio>
#include <utility>

namespace xmrig {

namespace {

bool decodeXlsHex(const rapidjson::Value &arg, uint8_t *out, size_t size)
{
    return arg.IsString() && XlsWork::decode(arg.GetString(), arg.GetStringLength(), out, size);
}

// Only print known codes, never arbitrary text received over the network.
const char *xlsError(const rapidjson::Value &error)
{
    if (error.IsArray() && error.Size() && error[0].IsInt()) {
        switch (error[0].GetInt()) {
        case 21: return "stale job";
        case 22: return "duplicate share";
        case 23: return "invalid or low difficulty share";
        case 24: return "invalid address";
        case 28: return "rate limited";
        case 30: return "pool busy";
        default: break;
        }
    }
    return "XLS request rejected";
}

} // namespace


void Client::loginXls()
{
    using namespace rapidjson;
    char session[48];
    std::snprintf(session, sizeof(session), "xls-%" PRId64, m_sequence);
    setRpcId(session);
    m_jobs = 0;
    m_xlsState = XlsState::Subscribe;
    m_xlsDeadline = Chrono::steadyMSecs() + 30000;

    Document doc(kObjectType);
    Value params(kArrayType);
    params.PushBack(StringRef(APP_ID "/" APP_VERSION), doc.GetAllocator());
    JsonRequest::create(doc, m_sequence, "mining.subscribe", params);
    m_xlsRequest = send(doc);
    if (m_xlsRequest < 0) {
        close();
    }
}


bool Client::parseXls(const rapidjson::Value &doc)
{
    using namespace rapidjson;
    const auto &id = Json::getValue(doc, "id");
    const auto &error = Json::getValue(doc, "error");
    const auto &result = Json::getValue(doc, "result");

    if (id.IsNull()) {
        const auto &method = Json::getValue(doc, "method");
        if (!method.IsString()) {
            return false;
        }
        // Difficulty is an exact integer in each notify. The separate
        // set_difficulty is a floating point hint in pool-specific units.
        if (method != "mining.notify") {
            return true;
        }
        return (m_xlsState == XlsState::AwaitJob || m_xlsState == XlsState::Mining) &&
               parseXlsJob(Json::getValue(doc, "params"));
    }

    if (!id.IsInt64()) {
        return false;
    }

    const int64_t seq = id.GetInt64();
    if (m_xlsState == XlsState::Subscribe || m_xlsState == XlsState::Authorize) {
        if (seq != m_xlsRequest || !error.IsNull()) {
            LOG_ERR("%s XLS login failed: %s", tag(), xlsError(error));
            return false;
        }
        if (m_xlsState == XlsState::Subscribe) {
            if (!result.IsArray() || result.Size() < 3 || !result[2].IsUint() || result[2].GetUint() != 4) {
                return false;
            }
            Document request(kObjectType);
            Value args(kArrayType);
            args.PushBack(m_user.toJSON(), request.GetAllocator());
            args.PushBack(m_password.toJSON(), request.GetAllocator());
            JsonRequest::create(request, m_sequence, "mining.authorize", args);
            m_xlsState = XlsState::Authorize;
            m_xlsRequest = send(request);
            return m_xlsRequest >= 0;
        }
        if (!result.IsTrue()) {
            return false;
        }
        m_xlsState = XlsState::AwaitJob;
        return true;
    }

    handleSubmitResponse(seq, result.IsTrue() && error.IsNull() ? nullptr : xlsError(error));
    return true;
}


bool Client::parseXlsJob(const rapidjson::Value &p)
{
    if (!p.IsArray() || p.Size() != 9 || !p[0].IsString() || !p[0].GetStringLength() ||
        p[0].GetStringLength() > 160 || !p[3].IsUint() || !p[6].IsBool() || !p[7].IsUint64()) {
        return false;
    }
    for (size_t i = 0; i < p[0].GetStringLength(); ++i) {
        const unsigned char c = p[0].GetString()[i];
        if (c < 33 || c > 126) {
            return false;
        }
    }

    XlsWork work;
    XlsWork::Hash target{}, seed{};
    uint8_t header[XlsWork::kHeaderSize], first[8], last[8];
    const uint64_t diff = p[7].GetUint64();
    if (!decodeXlsHex(p[1], header, sizeof(header)) || !decodeXlsHex(p[2], seed.data(), seed.size()) ||
        !decodeXlsHex(p[4], first, sizeof(first)) || !decodeXlsHex(p[5], last, sizeof(last)) ||
        !decodeXlsHex(p[8], target.data(), target.size()) ||
        !work.assign(header, sizeof(header), p[3].GetUint(), XlsWork::readBE(first), XlsWork::readBE(last), diff, target)) {
        return false;
    }

    Job job(false, Algorithm::RX_0, m_rpcId);
    job.setXls(work);
    job.setDiff(diff);
    if (!job.setId(p[0].GetString()) || !job.setBlob(p[1].GetString()) || job.isNicehash() ||
        !job.setSeedHash(p[2].GetString()) || !verifyAlgorithm(job.algorithm(), "rx/0")) {
        return false;
    }

    m_xlsDeadline = Chrono::steadyMSecs() + 180000;
    if (m_xlsState == XlsState::Mining && m_job == job) {
        return true;
    }

    m_job = std::move(job);
    if (m_xlsState == XlsState::AwaitJob) {
        m_failures = 0;
        m_xlsState = XlsState::Mining;
        m_listener->onLoginSuccess(this);
    }
    ++m_jobs;
    m_listener->onJobReceived(this, m_job, p);
    return true;
}


int64_t Client::submitXls(const JobResult &result)
{
    if (m_xlsState != XlsState::Mining || !result.diff || m_results.size() >= 512) {
        return -1;
    }

    // The nonce includes the interval from the originating job, even if a
    // newer notify arrived between computation and submission.
    char nonce[17], hash[65];
    std::snprintf(nonce, sizeof(nonce), "%016" PRIx64, result.nonce);
    Cvt::toHex(hash, sizeof(hash), result.result(), 32);

    using namespace rapidjson;
    Document doc(kObjectType);
    auto &allocator = doc.GetAllocator();
    Value args(kArrayType);
    args.PushBack(m_user.toJSON(), allocator);
    args.PushBack(result.jobId.toJSON(), allocator);
    args.PushBack(Value(nonce, allocator), allocator);
    args.PushBack(Value(hash, allocator), allocator);
    JsonRequest::create(doc, m_sequence, "mining.submit", args);

    const int64_t seq = send(doc);
    if (seq < 0) {
        close();
    }
    else {
        m_results[seq] = SubmitResult(seq, result.diff, result.actualDiff(), 0, result.backend);
    }
    return seq;
}

} // namespace xmrig
