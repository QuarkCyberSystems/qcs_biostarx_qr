# Vulnerability scan notes

The image contains a Debian system, MariaDB, Redis, nginx, Node, Chromium and Frappe. A scanner lists every known
issue in all of them, whether or not this app uses that part. Each release is scanned after it is published.

## How the image is protected

- Only port 8080 is published, by default on `127.0.0.1`. MariaDB and Redis listen inside the container only.
- The proxy should pass only the API address from the internet (see "Limit what the internet can reach" in
  [INSTALL.md](INSTALL.md)). The API needs a key and secret, and accepts only a user id and three options.
- The build tools (npm, yarn, esbuild and Frappe's build-time packages) are not in the image.

## Known findings without a fix

| Component | Finding | Why it is accepted for now |
|---|---|---|
| orjson (Python) | CVE-2026-120506, critical: memory corruption when writing nested lists | Frappe uses it to write responses. This API's responses contain no lists. No fixed version exists yet (checked 2026-12-22). Limiting the public address to the API keeps other pages out of reach. |
| gawk (Debian) | CVE-2026-40468, CVE-2026-40469, critical | A command-line tool; this app does not pass it any request data. No Debian fix yet. |
| libxml2 (Debian) | CVE-2026-6653, critical: denial of service from crafted XML | The API accepts no XML. No Debian fix yet. |
| Other Debian packages | High and lower | Debian has not published fixes. A new image picks them up when it does. |

The admin pages also contain browser libraries compiled into Frappe's own files (dompurify and tiptap, for example).
A scan of the image does not list those. They are updated with Frappe, in a new image.
