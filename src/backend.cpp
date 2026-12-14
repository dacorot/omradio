#include "backend.h"

#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QDir>
#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSaveFile>
#include <QSet>
#include <QSharedPointer>
#include <QStandardPaths>
#include <QUrlQuery>
#include <algorithm>

namespace {
QVariant station(const QString &name, const QString &url, const QString &tag, const QString &city) {
    return QVariantMap{{"name", name}, {"url", url}, {"tag", tag}, {"city", city}, {"favorite", false}};
}
}

Backend::Backend(QObject *parent) : QObject(parent) {
    m_stations = {
        station("Estrella Estéreo 104.3", "http://audio.estrellacolombia.com:8006/", "104.3 FM", "Medellín"),
        station("Radio Paradise", "https://stream.radioparadise.com/mp3-192", "Eclectic mix", "Internacional"),
        station("Groove Salad", "https://ice1.somafm.com/groovesalad-128-mp3", "SomaFM · chill", "Internacional"),
        station("Secret Agent", "https://ice1.somafm.com/secretagent-128-mp3", "SomaFM · downtempo", "Internacional"),
        station("Lush", "https://ice1.somafm.com/lush-128-mp3", "SomaFM · dreamy", "Internacional"),
        station("Drone Zone", "https://ice1.somafm.com/dronezone-128-mp3", "SomaFM · ambient", "Internacional")
    };
    m_favoritesPath = QStandardPaths::writableLocation(QStandardPaths::AppConfigLocation) + "/favorites.json";
    loadFavorites();
    for (QVariant &value : m_stations) {
        QVariantMap map = value.toMap();
        map["favorite"] = m_favoriteUrls.contains(map.value("url").toString());
        value = map;
    }
}

QString Backend::stationName() const {
    return m_selectedIndex >= 0 && m_selectedIndex < m_stations.size()
        ? m_stations.at(m_selectedIndex).toMap().value("name").toString() : QString();
}

QUrl Backend::streamUrl() const {
    return m_selectedIndex >= 0 && m_selectedIndex < m_stations.size()
        ? QUrl(m_stations.at(m_selectedIndex).toMap().value("url").toString()) : QUrl();
}

void Backend::selectStation(int index) {
    if (index < 0 || index >= m_stations.size() || index == m_selectedIndex)
        return;
    m_selectedIndex = index;
    emit selectedIndexChanged();
}

void Backend::addStation(const QString &name, const QUrl &url) {
    const QString trimmedName = name.trimmed();
    if (trimmedName.isEmpty() || !url.isValid() || url.scheme().isEmpty())
        return;
    m_stations.append(station(trimmedName, url.toString(), "Custom stream", "Personalizadas"));
    emit stationsChanged();
}

void Backend::toggleFavorite(int index) {
    if (index < 0 || index >= m_stations.size())
        return;
    QVariantMap map = m_stations.at(index).toMap();
    const QString url = map.value("url").toString();
    const bool favorite = !map.value("favorite").toBool();
    map["favorite"] = favorite;
    m_stations[index] = map;
    if (favorite)
        m_favoriteUrls.insert(url);
    else
        m_favoriteUrls.remove(url);
    saveFavorites();
    emit stationsChanged();
}

void Backend::loadFavorites() {
    QFile file(m_favoritesPath);
    if (!file.open(QIODevice::ReadOnly))
        return;
    const QJsonArray urls = QJsonDocument::fromJson(file.readAll()).object().value("urls").toArray();
    for (const QJsonValue &url : urls)
        if (url.isString())
            m_favoriteUrls.insert(url.toString());
}

void Backend::saveFavorites() const {
    const QFileInfo info(m_favoritesPath);
    QDir().mkpath(info.absolutePath());
    QSaveFile file(m_favoritesPath);
    file.setDirectWriteFallback(false);
    if (!file.open(QIODevice::WriteOnly))
        return;
    QJsonArray urls;
    for (const QString &url : m_favoriteUrls)
        urls.append(url);
    file.write(QJsonDocument(QJsonObject{{"urls", urls}}).toJson(QJsonDocument::Compact));
    file.commit();
}

void Backend::refreshStations() {
    if (m_loading)
        return;

    m_loading = true;
    emit loadingChanged();
    const auto remote = QSharedPointer<QVariantList>::create();
    const auto seenStreams = QSharedPointer<QSet<QString>>::create();
    const auto pending = QSharedPointer<int>::create(2);
    auto finishReply = [this, remote, seenStreams, pending](QNetworkReply *reply) {
        if (reply->error() == QNetworkReply::NoError) {
            const QJsonArray values = QJsonDocument::fromJson(reply->readAll()).array();
            for (const QJsonValue &value : values) {
                const QJsonObject object = value.toObject();
                const QString name = object.value("name").toString().trimmed();
                const QString stream = object.value("url_resolved").toString(object.value("url").toString()).trimmed();
                if (name.isEmpty() || stream.isEmpty() || seenStreams->contains(stream))
                    continue;
                seenStreams->insert(stream);
                const QString city = object.value("city").toString().trimmed();
                const QString state = object.value("state").toString().trimmed();
                const QString location = city.isEmpty() ? state : city;
                const QString cityName = location.isEmpty() ? QStringLiteral("Colombia") : location;
                QVariant stationValue = station(name, stream, QStringLiteral("Radio Browser"), cityName);
                QVariantMap map = stationValue.toMap();
                map["favorite"] = m_favoriteUrls.contains(stream);
                remote->append(map);
            }
        }
        reply->deleteLater();
        if (--(*pending) > 0)
            return;

        std::stable_sort(remote->begin(), remote->end(), [](const QVariant &left, const QVariant &right) {
            const auto l = left.toMap();
            const auto r = right.toMap();
            const bool lm = l.value("tag").toString().contains("medell", Qt::CaseInsensitive);
            const bool rm = r.value("tag").toString().contains("medell", Qt::CaseInsensitive);
            return lm && !rm;
        });
        if (!remote->isEmpty()) {
            std::stable_sort(remote->begin(), remote->end(), [](const QVariant &left, const QVariant &right) {
                const auto l = left.toMap();
                const auto r = right.toMap();
                const QString lc = l.value("city").toString();
                const QString rc = r.value("city").toString();
                if (lc.compare(rc, Qt::CaseInsensitive) != 0)
                    return lc.localeAwareCompare(rc) < 0;
                return l.value("favorite").toBool() && !r.value("favorite").toBool();
            });
            m_stations = *remote;
            m_selectedIndex = 0;
            emit stationsChanged();
            emit selectedIndexChanged();
        }
        m_loading = false;
        emit loadingChanged();
    };

    const QStringList cities = {QString(), QStringLiteral("Medellin")};
    for (const QString &city : cities) {
        QUrl url("https://de1.api.radio-browser.info/json/stations/search");
        QUrlQuery query;
        query.addQueryItem("countrycode", "CO");
        query.addQueryItem("hidebroken", "true");
        query.addQueryItem("limit", "1000");
        query.addQueryItem("order", "clickcount");
        query.addQueryItem("reverse", "true");
        if (!city.isEmpty())
            query.addQueryItem("city", city);
        url.setQuery(query);
        QNetworkReply *reply = m_network.get(QNetworkRequest(url));
        connect(reply, &QNetworkReply::finished, this, [finishReply, reply] { finishReply(reply); });
    }
}
