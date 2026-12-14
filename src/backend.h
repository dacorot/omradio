#pragma once

#include <QObject>
#include <QNetworkAccessManager>
#include <QSet>
#include <QVariantList>
#include <QUrl>

class Backend : public QObject {
    Q_OBJECT
    Q_PROPERTY(QVariantList stations READ stations NOTIFY stationsChanged)
    Q_PROPERTY(int selectedIndex READ selectedIndex NOTIFY selectedIndexChanged)
    Q_PROPERTY(QString stationName READ stationName NOTIFY selectedIndexChanged)
    Q_PROPERTY(QUrl streamUrl READ streamUrl NOTIFY selectedIndexChanged)
    Q_PROPERTY(bool loading READ loading NOTIFY loadingChanged)

public:
    explicit Backend(QObject *parent = nullptr);

    QVariantList stations() const { return m_stations; }
    int selectedIndex() const { return m_selectedIndex; }
    QString stationName() const;
    QUrl streamUrl() const;
    bool loading() const { return m_loading; }
    Q_INVOKABLE void selectStation(int index);
    Q_INVOKABLE void addStation(const QString &name, const QUrl &url);
    Q_INVOKABLE void toggleFavorite(int index);
    Q_INVOKABLE void refreshStations();

signals:
    void stationsChanged();
    void selectedIndexChanged();
    void loadingChanged();

private:
    QVariantList m_stations;
    int m_selectedIndex = 0;
    bool m_loading = false;
    QNetworkAccessManager m_network;
    QSet<QString> m_favoriteUrls;
    QString m_favoritesPath;

    void loadFavorites();
    void saveFavorites() const;
};
