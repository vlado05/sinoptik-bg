# Sinoptik BG for Home Assistant

Custom Home Assistant integration that reads weather information directly from the public Sinoptik.bg pages. No API key or external weather provider is required.

> **Development status:** This integration is under development. Do not install it in a production Home Assistant instance yet. The parser still needs to be verified against the live HTML returned to Home Assistant, and the integration needs a live Home Assistant test.

## Planned installation with HACS

After the first stable release is published:

1. Open **HACS** in Home Assistant.
2. Open the three-dot menu and choose **Custom repositories**.
3. Add `https://github.com/vlado05/sinoptik-bg`.
4. Select **Integration** as the category and add the repository.
5. Find **Sinoptik BG** in HACS and install it.
6. Restart Home Assistant.
7. Go to **Settings → Devices & Services → Add Integration**.
8. Search for **Sinoptik BG**.

## Location

Enter the location slug from the Sinoptik URL, without the domain.

For Plovdiv:

```
plovdiv-bulgaria-100728193
```

You can also paste the full Sinoptik city URL; the integration extracts the slug.

## Update interval

The default refresh interval is 10 minutes. It can be changed during setup or later in the integration options. Allowed interval: 5–180 minutes.

## Data

The integration is designed to provide a Home Assistant weather entity with current conditions and hourly/daily forecasts. Data availability depends on the fields present in the Sinoptik page and successful parsing.

## Validation

GitHub Actions checks Python syntax, JSON files, and parser unit tests. These automated tests do not replace a live test against the current Sinoptik HTML and a running Home Assistant instance.

## Notes

Sinoptik.bg does not provide a public API for this integration. The integration parses the site's HTML, so changes to the website may require parser updates.

This project is independent and is not affiliated with Sinoptik.bg. The legacy `BG Vremeto` integration is separate and is not modified by this project.
