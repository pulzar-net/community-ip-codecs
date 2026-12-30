# community-ip-codecs

The index of community codecs for IP devices on [Pulzr](https://pulzr.net):
plugs, lights, cameras and anything else on a gateway's LAN that speaks its
own protocol over IP. Each codec lives in its author's own repository; this
repository lists it, by tag and commit, once it has been reviewed. Pulzr reads
this index and offers every listing in its Device Library, under IP.

| Listing | Repository | Kinds |
|---|---|---|
| [Tuya Smart Plug](codecs/tuya-plug.json) | [The1TrueJoe/pulzr-tuya](https://github.com/The1TrueJoe/pulzr-tuya) | plug |
| [Tuya Smart Light](codecs/tuya-light.json) | [The1TrueJoe/pulzr-tuya](https://github.com/The1TrueJoe/pulzr-tuya) | light |
| [Starlink Dish](codecs/starlink-dish.json) (untested) | [pulzar-net/pulzr-starlink](https://github.com/pulzar-net/pulzr-starlink) | uplink, satellite |

## How it fits together

```
your repository                 this index                    Pulzr
types/plug/device.json   <-- codecs/tuya-plug.json  --->  Device Library, IP
types/plug/commands.json      repo, tag, commit, path        Add: the type, at that commit
types/plug/decoder.js                                        Update: a newer listing
lib/*.js (a library)                                         Report Problem: an issue on your repository
```

A codec is a Pulzr IP device package: `device.json` (what the device is,
the hosts its codec may reach beyond the LAN, its libraries), `commands.json`
(what it can be told, and by whom), and `decoder.js`, which turns each command
into requests the gateway makes to the device (`ip.http`, `ip.tcp`,
`ip.udp`). See Pulzr's docs, [IP devices](https://app.pulzr.net/docs/ip-devices).

A codec can use a **library**: modules in a repository with a
`pulzr-library.json`, named in `device.json` by repository and tag and taken
with `require('<library>/<module>')`. Only the modules a codec requires go
into it, so a plug's codec does not carry a light's. pulzr-tuya is one.

## Listing a codec

1. Put the package in a public repository with a licence (MIT, Apache-2.0
   or another GitHub recognises), with `examples/*.json`, each a command and
   the device's recorded answers: `{"fn": "encodeDownlink", "input": {...},
   "expect": {...}}`.
2. Tag a release (`v1.0.0`).
3. Open a pull request here adding `codecs/<id>.json`:

   ```json
   {
     "$schema": "../schema/listing.schema.json",
     "id": "acme-plug",
     "name": "Acme Smart Plug",
     "vendor": "Acme",
     "description": "Acme Wi-Fi plugs over their local HTTP API: on, off and metering.",
     "kinds": ["plug"],
     "repo": "you/acme-pulzr",
     "ref": "v1.0.0",
     "commit": "<the commit v1.0.0 names>",
     "path": "types/plug",
     "logo": "logo.svg",
     "maintainers": ["you"]
   }
   ```

4. CI checks it: `python tools/check.py codecs/acme-plug.json` (`pip install
   jsonschema` first) holds the listing to the repository, and
   [`pulzr-codec test`](https://oss.pulzr.net/pulzr-codec/testing) runs the
   package's examples at the pinned commit. A maintainer reviews the codec
   itself and merges.

An agent connected to Pulzr over MCP can do all of this with you: find the
device on a gateway's LAN, read its web UI, capture its traffic, write and
test the codec, and draft the listing.

### What review looks for

- It does what the listing says, on a real device (say which in the pull
  request). One written without the device, against its documented protocol
  and a mock, may be listed with `"tested": false`: Pulzr shows it as
  **Untested**, and its README says so first. Drop the flag in a later pull
  request once someone has run it on a device.
- Every request goes where the device's own protocol goes. Hosts beyond the
  LAN are only those `device.json` lists in `cloud.hosts`, and only what the
  device needs (a vendor's sign-in for its local key, not telemetry).
- Nothing in the repository names a person, a site or a real device's key.
  Examples use made-up keys.
- Secrets stay secrets: a key reaches Pulzr as the device's login (sealed),
  never in a command's answer or a log line.

### Updating

Tag a new release in your repository and open a pull request changing `ref`
and `commit`. Pulzr offers the update to every organization using the listing;
each moves when it chooses, and can go back.

## Reporting a problem

**Report Problem** on a device type from this index (in Pulzr, or an agent's
`report_codec_problem`) opens an issue on the codec's own repository, under
the reporter's own GitHub account: through their linked GitHub sign-in when
they have one, otherwise as a prepared issue they submit. It carries the
listing, the version, the command and the codec's answer, never a key, a
password or an organization's name.

Authors can copy [`templates/pulzr-report.md`](templates/pulzr-report.md) to
their repository's `.github/ISSUE_TEMPLATE/` so these reports arrive labelled.

## Removing a listing

A listing whose repository goes away, turns private, or whose tag moves fails
the weekly check and is removed. Organizations already using it keep the
revision they have.

## Licence

This index is MIT. Each codec is under its own repository's licence.
