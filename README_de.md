# digitalSTROM-Integration für Home Assistant
Mit dieser Integration können Sie Ihren digitalSTROM-Server (dSS) mit Home Assistant verbinden.

Dieses Repository ist Druesels Fork von [Mat931/digitalstrom-homeassistant](https://github.com/Mat931/digitalstrom-homeassistant). Es folgt der Original-Integration und enthält fork-spezifische Änderungen für lokale Tests und zusätzliche digitalSTROM-Funktionen.

## Installation über HACS
1. Installieren Sie [HACS](https://hacs.xyz/).
2. Mit dem folgenden MY-Button können Sie Druesels Fork `digitalstrom-homeassistant` als "Custom Repository" hinzufügen:

    [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Druesel&repository=digitalstrom-homeassistant&category=integration)

   Alternativ können Sie dieses Repository (`https://github.com/Druesel/digitalstrom-homeassistant`) manuell als "Custom Repository" zu HACS hinzufügen und den Typ `Integration` auswählen.
4. Laden Sie die digitalSTROM-Integration mit Hilfe von HACS herunter.
5. Starten Sie Home Assistant neu.

## Manuelle Installation
1. Kopieren Sie den `custom_components`-Ordner aus diesem Repository in Ihre Home Assistant-Installation.
2. Starten Sie Home Assistant neu.

## Einrichtung
1. Mit dem folgenden MY-Button können Sie die Einrichtung der digitalSTROM-Integration starten:
   
   [![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=digitalstrom)

   Alternativ können Sie `Einstellungen`, `Geräte & Dienste` aufrufen. Diese Integration unterstützt "Auto Discovery" und sollte Ihre dSS-Instanz automatisch entdecken.
2. Geben Sie Nutzername und Passwort des digitalSTROM-Servers ein.
3. Wenn Sie ein selbst-signiertes Zertifikat auf dem dSS nutzen müssen Sie dessen [SHA-256 Fingerabdruck herausfinden](https://github.com/Druesel/digitalstrom-homeassistant/blob/main/certificate_fingerprint_de.md). Dieser Fingerabdruck wird genutzt, um die Identität des Servers zu bestätigen.
4. Im folgenden Schritt können Sie prüfen, ob Ihren digitalSTROM-Geräten die richtigen Zonen zugeordnet wurden.

## 1.1.1 – Bedienung im Raum

Bei der Einrichtung und später unter den Integrationsoptionen lassen sich Anwendungen von der Stimmungsauswahl ausschließen. Audio und Video sind vorausgewählt. Eine leere Liste zeigt alle aktiven Anwendungen. Markisen gehören zu Schatten. Der Filter ändert weder Ereignisse noch Raumtasten. Folgeregler erhalten den vom dSS gemeldeten Stellwert ohne eigenen Thermostat. Die Tasten **Schlafen**, **Aufwachen**, **Standby**, **Auto Standby** und **Deep Off** senden einen einzelnen Aufruf an den gesamten Raum ohne Gruppenfilter. Welche Geräte reagieren, hängt von der dSS-Konfiguration ab. Der Tastendruck ist keine Rückmeldung über den Zustand.

Auf der Geräteseite des Raums führt der Bereichsname zu den zugeordneten Geräten. Bestehende Bereichszuordnungen bleiben erhalten. Temperatur, Feuchte, Helligkeit und Bewegung werden nicht nochmals am Raum angelegt. Auch abweichende Sammelwerte entfallen. Vor dem Update Verweise auf diese Raumwerte und die entfallenden Auswahllisten prüfen. Ihre bisherigen Registry-Einträge werden deaktiviert. Stellwert, Temperaturregelung, Lichtstatus und Wohnungsschalter bleiben erhalten.

## 1.1.0 – Raumzustände und Szenen

**Migration:** Vor dem Update alle Verweise auf digitalSTROM-Raumszenen prüfen. Die alten scene-Entitäten werden aus der Registry entfernt. Wohnungsschalter bleiben erhalten. Für jede aktive Raum-Farbgruppe gibt es eine Auswahl. Der letzte Szenenaufruf und der aktuelle Lichtzustand können voneinander abweichen. Bei der Auswahl angezeigte Wohnungsszenen sind nur zur Information bestimmt.

Die Aktion `digitalstrom.call_scene` erwartet zone_id und scene_id (technische dSS-Nummer). Mit group_id wird eine einzelne Gruppe angesprochen. Ohne group_id geht der Aufruf an den ganzen Raum. Die Unterstützung einzelner Szenen hängt vom dSS ab. force ist standardmäßig aus.

`digitalstrom_scene_called` meldet direkte Gruppenaufrufe mit zone_id, group_id, scene_id, nummer, bezeichnung, stimmung, zone_name und config_entry_id. Wiederholungen werden gemeldet. Reine Statusabfragen und der Abgleich nach einem Wohnungsaufruf lösen dieses Ereignis nicht aus.

Der Stellwert nutzt controlValue des Apartment-Status. Unter den Integrationsoptionen lassen sich Controller für den Geräteimport ausschließen. HA->dSS (AppDaemon) ist standardmäßig ausgeschlossen. Bestehende deaktivierte Spiegel bleiben deaktiviert.

Test mit Python 3.12 und aiohttp: `python test_server/test_rooms.py`.
