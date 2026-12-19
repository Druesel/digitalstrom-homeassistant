# digitalSTROM integration for Home Assistant
This integration allows you to connect your digitalSTROM server (dSS) to Home Assistant.

This repository is Druesel's fork of [Mat931/digitalstrom-homeassistant](https://github.com/Mat931/digitalstrom-homeassistant). It tracks the original integration and contains fork-specific changes for local testing and additional digitalSTROM functionality.

[🇩🇪 Deutsche Übersetzung](https://github.com/Druesel/digitalstrom-homeassistant/blob/main/README_de.md)

[Join the discord server](https://discord.gg/uTDweuNnHq)

## Installation using HACS
1. Download and install [HACS](https://hacs.xyz/).
2. Click this MY button to add Druesel's `digitalstrom-homeassistant` fork as a custom repository:

    [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Druesel&repository=digitalstrom-homeassistant&category=integration)

   Alternatively you can manually add this repository (`https://github.com/Druesel/digitalstrom-homeassistant`) as a custom repository in HACS and select the type `Integration`.
4. Download the digitalSTROM integration using HACS.
5. Restart Home Assistant.

## Manual Installation
1. Copy the `custom_components` folder from this repository into your Home Assistant installation.
2. Restart Home Assistant.

## Setup
1. Click the MY button below to setup the digitalSTROM integration.
   
   [![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=digitalstrom)

   Alternatively you can navigate to `Settings`, `Devices & services`. This integration supports auto discovery and should automatically find your dSS instance.
2. Enter your username and password of your dSS.
3. If you are using a self-signed certificate on the dSS you need to [find out its SHA-256 fingerprint](https://github.com/Druesel/digitalstrom-homeassistant/blob/main/certificate_fingerprint.md). This fingerprint is used to verify the identity of the server.
4. In the next step you can check if the correct areas got assigned to your digitalSTROM devices.

## 1.1.1 room controls

Choose which scene selectors to exclude during setup or in integration options. Audio and video are excluded by default. Clear the list to show all active groups. Awnings are included in shading. Events and room commands are unaffected. Follower zones expose their own dSS control value without a thermostat. Sleep, wake, standby, auto standby and deep off buttons address one room without a group filter. Device responses depend on dSS configuration. Follow the area link on the room device to see assigned devices. Check references before updating. The integration disables obsolete room selectors and room temperature, humidity, brightness and motion summaries, including aggregates. Individual device sensors, heating control values and apartment switches remain.

## 1.1.0 breaking change

Migrate references to room scene entities before updating. These registry entries are removed. Use room selects or digitalstrom.call_scene with zone_id, group_id and the technical scene_id. Omitting group_id addresses the entire room. Apartment switches remain. The integration also restores control values, renews rejected sessions once and supports controller exclusions. See [migration notes](README_de.md).
