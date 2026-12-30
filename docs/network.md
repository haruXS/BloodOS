# Network and Web (v0.7)

Networking is opt-in and experimental. Use trusted local fixtures only. The E1000 driver, IPv4/ARP, DHCP/DNS, single-connection TCP client, HTTP parser and Web viewer run in kernel mode; they are not a hardened browser sandbox. Default launchers use `-nic none`. `BLOOD_NET=1` attaches QEMU's E1000 with user networking, without inbound port forwarding. The guest still begins offline: use `net on` in Terminal or the Web Offline/Online toggle. `net off` disables guest networking and `netinfo` reports state.

## Local demo

Build with `make`, then run this in a host terminal:

```sh
python3 scripts/test-web.py --serve
```

The server binds only `127.0.0.1:8000`; Ctrl-C stops it. In a second terminal:

```sh
BLOOD_NET=1 make run-desktop
```

VNC listens on **127.0.0.1:5901** by default, with no authentication or encryption. Keep it on loopback. Open Web from the fourth dock icon, enable Online (or run `net on` in Terminal), and press Enter on its default URL, `http://10.0.2.2:8000/`. The host browser URL is `http://127.0.0.1:8000/`; inside QEMU, `10.0.2.2` is the host gateway, while `127.0.0.1` refers to the guest itself.

![Actual QEMU Web window](images/web.png)

Ctrl-L clears and focuses the ASCII address field (240 characters). Reload fetches again; Back stores one prior URL. Follow first link recognizes the first quoted lowercase `href=` with an absolute `http://` or root-relative path. It does not implement general URL resolution or arbitrary clickable links. After leaving address editing, `j` and `k` scroll eight lines. Headings and links receive simple colors; text uses a limited ASCII bitmap font. HTML rendering is a small tag-stripping viewer, without DOM, CSS layout, images, JavaScript, forms, cookies, downloads of subresources or general browser compatibility.

## Shell and saving

```sh
BLOOD_NET=1 make run
```

At `blood>`:

```text
netinfo
net on
get http://10.0.2.2:8000/
download http://10.0.2.2:8000/ /page.html
net off
```

`get` prints status, body length and printable body bytes. `download URL /PATH` saves response bytes to a new BloodFS file; an existing destination is refused. GUI Save uses the fixed new path `/download.html`. Both need a dedicated data disk attached with `DATA_IMAGE`; create one with `python3 scripts/make-data.py ../BloodOS-my-data.img` and keep it outside `build/`. BloodFS limits remain 32 KiB per file, 60 entries and 95-byte ASCII absolute paths, even though HTTP can receive larger responses. Never share a writable image between running guests. Saved material is data; use only trusted content and do not run downloaded programs.

## Protocol limits

Only plaintext HTTP GET over IPv4 is supported. HTTPS returns error 2, with no downgrade. There is no TLS, IPv6, authentication, redirect following or decompression. Responses use HTTP/1.0 or HTTP/1.1 framing with Content-Length, simple chunked transfer, or connection close. Unsupported transfer encodings, chunk extensions/trailers, malformed or truncated responses are rejected. Total received response capacity is 57,344 bytes including headers; headers are limited to 8,192 bytes. The HTTP URL parser accepts at most 1,024 bytes; the shell and GUI input impose smaller limits. One connection runs synchronously with bounded polling/retry loops and can temporarily block the UI. Packet loss, reordering, large or modern public sites and real NIC hardware are not general compatibility targets.

Errors: 1 invalid URL; 2 HTTPS unsupported; 3 offline; 4 DNS failure; 5 timeout; 6 TCP reset; 7 capacity; 8 invalid response; 9 unsupported transfer encoding. A non-2xx HTTP status is displayed as a response rather than automatically treated as a transport failure.

## Tests

```sh
make audit
make test-http
make test-web
make test-dns
make test-download
python3 scripts/test-boot.py 28
```

Tests use local loopback fixtures and real QEMU guest execution; no Internet is required after tool setup. HTTP checks live unpredictable bytes, multiple TCP segments, 404, split/chunked responses, malformed/truncated responses, HTTPS refusal and retry. Web checks USB input, navigation, Back, exact BloodFS bytes, refusal to overwrite and a screenshot. DNS checks parser bounds, compressed answers, DHCP application, offline default and a private local UDP responder. Download checks offline refusal, exact disk bytes, existing-file preservation and persistence across reboot. DNS and download tests build temporary instrumented kernels; production kernel sources contain no fixture responders. Logs are under `build/logs/`. Run `test-web` only when its fixed loopback port 8000 is free. Emulator tests do not establish security, Internet compatibility or real-hardware support.
