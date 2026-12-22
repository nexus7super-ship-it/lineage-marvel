#!/usr/bin/env python3
"""Prüft den lolinet-Mirror auf neue Stock-Firmware für marvel und verifiziert sie.

Ohne Download: liest per HTTP-Range nur das ZIP-Verzeichnis und vbmeta.img (wenige MB)
und prüft die AVB-Signatur gegen Motorolas Schlüssel. Mit --download wird das ganze
Paket (ca. 10 GB, fortsetzbar) geladen und vollständig geprüft.

Aufruf (immer mit -I):
  python3 -I tools/fwcheck-lolinet.py                      # XT2605-1, RETEU
  python3 -I tools/fwcheck-lolinet.py --model XT2605-2
  python3 -I tools/fwcheck-lolinet.py --download dumps/firmware/neu
  python3 -I tools/fwcheck-lolinet.py --download DIR --build A171WEH.36-31 --sums SHA256-LISTE
                                                           # genau diese Version, jede Datei per SHA256 geprüft
                                                           # (liegt das ZIP schon in DIR, ohne Netz)
Exit-Code: 0 = nichts Neues (nur bekannt/älter), 10 = neuere Firmware gefunden, 1 = Fehler/Prüfung fehlgeschlagen.
"""
import argparse
import hashlib
import os
import re
import struct
import subprocess
import sys
import urllib.request
import zipfile
import zlib

BASE = 'https://mirrors.lolinet.com/firmware/lenomola/2026/marvel/official'
# Bekannte, geprüfte Firmware (notes/geraet-firmware.md)
KNOWN_BUILDS = {'A171WEH.36-31'}
KNOWN_ANDROID = 17
KNOWN_ROLLBACK_INDEX = 9
# Motorolas AVB-Schlüssel aus vbmeta.img von A171WEH.36-31 (sha1 des Public-Key-Blobs)
MOTOROLA_KEY_SHA1 = '27bcbab040b154eecdce885d6c0e6283cee9c227'
AVB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       '..', 'android', 'lineage', 'external', 'avb')
UA = {'User-Agent': 'fwcheck/1.0'}
MAX_CD = 16 << 20      # Obergrenzen für Daten aus dem Netz
MAX_VBMETA = 1 << 20


def http(url, rng=None, method='GET', limit=None):
    h = dict(UA)
    if rng:
        h['Range'] = 'bytes=%s' % rng
    req = urllib.request.Request(url, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        if method == 'HEAD':
            return r.headers
        if rng and r.status != 206:
            raise RuntimeError('Server kann keine Range-Anfragen: %s' % url)
        data = r.read(limit + 1 if limit else -1)
        if limit and len(data) > limit:
            raise RuntimeError('Antwort zu groß: %s' % url)
        return data


def list_packages(region, model):
    html = http('%s/%s/' % (BASE, region), limit=4 << 20).decode('utf-8', 'replace')
    pat = re.compile(r'href="[^"]*/(%s_MARVEL_%s_(\d+)_([A-Za-z0-9.\-]+)_subsidy-[^"/]*\.zip)"'
                     % (re.escape(model), re.escape(region)))
    return sorted({m.groups() for m in pat.finditer(html)}, key=lambda g: (int(g[1]), g[2]))


class RemoteZip:
    """Liest Verzeichnis und einzelne Dateien eines ZIP(64) auf einem HTTP-Server."""

    def __init__(self, url, size):
        self.url, self.size = url, size
        tail = http(url, '-%d' % 65536, limit=65536)
        e = tail.rfind(b'PK\x05\x06')
        if e < 0:
            raise RuntimeError('ZIP-Ende nicht gefunden')
        cd_size, cd_off = struct.unpack('<II', tail[e + 12:e + 20])
        if cd_off == 0xFFFFFFFF or cd_size == 0xFFFFFFFF:
            l = tail.rfind(b'PK\x06\x07', 0, e)
            z64_off = struct.unpack('<Q', tail[l + 8:l + 16])[0]
            z = http(url, '%d-%d' % (z64_off, z64_off + 55), limit=56)
            if z[:4] != b'PK\x06\x06':
                raise RuntimeError('ZIP64-Ende ungültig')
            cd_size, cd_off = struct.unpack('<QQ', z[40:56])
        if cd_size > MAX_CD:
            raise RuntimeError('ZIP-Verzeichnis zu groß')
        cd = http(url, '%d-%d' % (cd_off, cd_off + cd_size - 1), limit=cd_size)
        self.entries = {}
        p = 0
        while cd[p:p + 4] == b'PK\x01\x02':
            method, = struct.unpack('<H', cd[p + 10:p + 12])
            crc, csize, usize, nl, xl, cl = struct.unpack('<IIIHHH', cd[p + 16:p + 34])
            lho, = struct.unpack('<I', cd[p + 42:p + 46])
            name = cd[p + 46:p + 46 + nl].decode('utf-8', 'replace')
            extra = cd[p + 46 + nl:p + 46 + nl + xl]
            q = 0
            while q + 4 <= len(extra):
                hid, hl = struct.unpack('<HH', extra[q:q + 4])
                if hid == 1:
                    vals = list(struct.unpack('<%dQ' % (hl // 8), extra[q + 4:q + 4 + hl // 8 * 8]))
                    if usize == 0xFFFFFFFF:
                        usize = vals.pop(0)
                    if csize == 0xFFFFFFFF:
                        csize = vals.pop(0)
                    if lho == 0xFFFFFFFF:
                        lho = vals.pop(0)
                q += 4 + hl
            self.entries[name] = (method, crc, csize, usize, lho)
            p += 46 + nl + xl + cl

    def read(self, name, limit):
        method, crc, csize, usize, lho = self.entries[name]
        if csize > limit or usize > limit:
            raise RuntimeError('%s zu groß' % name)
        lh = http(self.url, '%d-%d' % (lho, lho + 29), limit=30)
        nl, xl = struct.unpack('<HH', lh[26:30])
        start = lho + 30 + nl + xl
        raw = http(self.url, '%d-%d' % (start, start + csize - 1), limit=csize)
        data = zlib.decompress(raw, -15) if method == 8 else raw
        if zlib.crc32(data) & 0xFFFFFFFF != crc:
            raise RuntimeError('CRC von %s falsch' % name)
        return data


def check_vbmeta(blob):
    """Gibt (ok, key_sha1, rollback_index, text) zurück."""
    sys.path.insert(0, os.path.abspath(AVB_DIR))
    import avbtool  # aus dem Lineage-Quellbaum (external/avb)
    h = avbtool.AvbVBMetaHeader(blob[:avbtool.AvbVBMetaHeader.SIZE])
    aux = 256 + h.authentication_data_block_size
    key = blob[aux + h.public_key_offset:aux + h.public_key_offset + h.public_key_size]
    key_sha1 = hashlib.sha1(key).hexdigest()
    sig_ok = avbtool.verify_vbmeta_signature(h, blob)
    alg = avbtool.lookup_algorithm_by_type(h.algorithm_type)[0]
    ok = sig_ok and alg != 'NONE' and key_sha1 == MOTOROLA_KEY_SHA1
    txt = 'Signatur %s, %s, Schlüssel %s (%s), Rollback-Index %d' % (
        'gültig' if sig_ok else 'UNGÜLTIG', alg, key_sha1[:12],
        'Motorola' if key_sha1 == MOTOROLA_KEY_SHA1 else 'FREMD', h.rollback_index)
    return ok, h.rollback_index, txt


def check_sums(path, sums):
    """Vergleicht jede Datei im ZIP mit einer sha256sum-Liste."""
    with open(sums) as f:
        want = {name: digest for digest, name in map(str.split, f)}
    with zipfile.ZipFile(path) as z:
        if sorted(z.namelist()) != sorted(want):
            print('Dateiliste im ZIP weicht ab')
            return False
        for name, digest in want.items():
            h = hashlib.sha256()
            with z.open(name) as f:
                for chunk in iter(lambda: f.read(1 << 24), b''):
                    h.update(chunk)
            if h.hexdigest() != digest:
                print('SHA256 falsch: %s' % name)
                return False
    print('Alle %d Dateien stimmen: %s' % (len(want), path))
    return True


def fetch(url, name, size, outdir):
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, name)
    if os.path.exists(path) and os.path.getsize(path) == size:
        return path  # curl -C - meldet bei fertigen Dateien einen Fehler
    print('Lade %s (%.1f GB) nach %s …' % (name, size / 1e9, outdir))
    subprocess.run(['curl', '-fL', '-C', '-', '--retry', '5', '-A', UA['User-Agent'],
                    '-o', path, url], check=True)
    if os.path.getsize(path) != size:
        raise RuntimeError('Größe stimmt nicht')
    return path


def download(url, name, size, outdir):
    path = fetch(url, name, size, outdir)
    print('Prüfe alle Dateien im ZIP (CRC) …')
    with zipfile.ZipFile(path) as z:
        bad = z.testzip()
        if bad:
            raise RuntimeError('Beschädigt: %s' % bad)
        ok, _, txt = check_vbmeta(z.read('vbmeta.img'))
    print('vbmeta (lokal): ' + txt)
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 24), b''):
            h.update(chunk)
    print('SHA256 %s  %s' % (h.hexdigest(), name))
    return ok


def download_build(a):
    """Lädt genau eine Version und prüft sie gegen eine SHA256-Liste."""
    pat = re.compile(r'%s_MARVEL_%s_\d+_%s_subsidy-.*\.zip' % tuple(map(re.escape, (a.model, a.region, a.build))))
    local = [f for f in (os.listdir(a.download) if os.path.isdir(a.download) else []) if pat.fullmatch(f)]
    for name in local:
        path = os.path.join(a.download, name)
        if zipfile.is_zipfile(path):  # unvollständige Downloads haben kein ZIP-Ende
            return 0 if check_sums(path, a.sums) else 1
    for name, _, build in list_packages(a.region, a.model):
        if build == a.build:
            url = '%s/%s/%s' % (BASE, a.region, name)
            size = int(http(url, method='HEAD')['Content-Length'])
            return 0 if check_sums(fetch(url, name, size, a.download), a.sums) else 1
    print('%s nicht auf dem Mirror gefunden.' % a.build)
    return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--model', default='XT2605-1')
    ap.add_argument('--region', default='RETEU')
    ap.add_argument('--download', metavar='DIR', help='neueste Version komplett laden und prüfen')
    ap.add_argument('--build', help='mit --download: genau diese Version statt der neuesten (braucht --sums)')
    ap.add_argument('--sums', metavar='DATEI', help='sha256sum-Liste der Dateien im Paket')
    a = ap.parse_args()
    if a.build or a.sums:
        if not (a.build and a.sums and a.download):
            ap.error('--build, --sums und --download gehören zusammen')
        return download_build(a)

    pkgs = list_packages(a.region, a.model)
    if not pkgs:
        print('Keine Pakete für %s/%s gefunden.' % (a.model, a.region))
        return 1
    new = False
    for name, android, build in pkgs:
        url = '%s/%s/%s' % (BASE, a.region, name)
        size = int(http(url, method='HEAD')['Content-Length'])
        rz = RemoteZip(url, size)
        ok, rbi, txt = check_vbmeta(rz.read('vbmeta.img', MAX_VBMETA))
        if build in KNOWN_BUILDS:
            state = 'bekannt'
        elif int(android) < KNOWN_ANDROID or rbi < KNOWN_ROLLBACK_INDEX:
            state = 'älter  '
        else:
            state = 'NEU    '
            new = True
        print('%s  Android %s  %s  %.1f GB  %d Dateien  [%s]' % (
            state, android, build, size / 1e9,
            len(rz.entries), 'echt' if ok else 'PRÜFUNG FEHLGESCHLAGEN'))
        print('         ' + txt)
        if state == 'NEU    ' and rbi > KNOWN_ROLLBACK_INDEX:
            print('         Achtung: höherer Rollback-Index als %d – danach kein Zurück zu älterer Firmware.'
                  % KNOWN_ROLLBACK_INDEX)
        if not ok:
            return 1
    if a.download:
        name, _, build = pkgs[-1]
        url = '%s/%s/%s' % (BASE, a.region, name)
        size = int(http(url, method='HEAD')['Content-Length'])
        if not download(url, name, size, a.download):
            return 1
    return 10 if new else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:  # klare Meldung statt Traceback
        print('Fehler: %s' % e)
        sys.exit(1)
