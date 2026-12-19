# Shard

Shard is a branded streaming-player project for Android TV, Fire TV and Android mobile, with a shared account service planned for future clients.

## Project status

Early development. The repository currently contains the Shard product plan and technical direction. The Android player will be based on a separately maintained fork of [Tiviate](https://github.com/Amitk2108/tiviate), subject to the upstream GPL-3.0 licence and its attribution/source-distribution requirements.

## Product goals

- A polished, original Shard identity and user experience.
- TV-first navigation that works reliably with a D-pad, OK, Back and Menu.
- Support for customer-provided, legally authorised playlist and media sources.
- Account activation, subscription status, expiry and device management through a Shard backend.
- A lightweight administrator interface for manually managing customer accounts.
- A separate iOS client using the same backend API.

## Planned components

| Component | Initial target | Responsibility |
|---|---|---|
| Shard Player | Android TV, Fire TV, Android | Playback and browsing client |
| Shard API | Existing VPS | Authentication, entitlement and device registration |
| Shard Admin | Web | Manual customer and subscription management |
| Shard iOS | iPhone | Separate iOS client using the shared API |

## Legal and content boundary

Shard is a player and account-management platform. It must not include, scrape, host or distribute television channels, films, series, playlists or credentials unless the operator has the necessary rights and permissions. Customers must use sources they are authorised to access.

The Tiviate-derived Android client is subject to GPL-3.0. Before distributing a modified build, comply with all applicable licence requirements, including preserving notices and providing the corresponding source code as required. Do not assume the Android client can be relicensed as closed-source proprietary software.

## Development

See [docs/PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md) for the initial product and architecture specification.

The first implementation milestone is to establish the Android fork, apply original Shard branding, and build a small authenticated API prototype. Do not commit passwords, API keys, signing keys, customer data or playlist credentials.
