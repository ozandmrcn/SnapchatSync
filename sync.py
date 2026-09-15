#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync.py — Snapchat Veri Arşiv Senkronizasyon Aracı

Bu araç, eskiden (olddata) ve yeni (newdata) indirdiğin Snapchat veri
dosyalarını TEK bir arşivde (synceddata) birleştirir. Temel kurallar:
  * Hiçbir veri silinmez; hep ekleme (birleşim) yapılır.
  * JSON arşivleri birleştirilir, tekrarlar temizlenir.
  * HTML sayfaları, orijinal Snapchat görüntüleyici formatına birebir
    uygun şekilde yeniden üretilir.
  * Hesap/Bitmoji gibi statik sayfalar ve medya dosyaları olduğu gibi
    kopyalanır (mevcut dosyalar ASLA üzerine yazılmaz).
  * Değişiklik yapılmadan önce eski json/ ve html/ klasörleri
    synceddata/backups/<zaman damgası>/ altına yedeklenir.
"""

import html as html_mod
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Sabitler
# ---------------------------------------------------------------------------

BORDER_OPEN = '<div style="border: ridge; border-radius: 25px; overflow: auto;">'
BORDER_CLOSE = '</div>'
RIGHTPANEL_CLOSE = '</div>'

# Geri dönüş (back) oku ikonu
BACK_SVG = ('<svg width="32" height="32" viewBox="0 0 32 32" fill="none" '
            'xmlns="http://www.w3.org/2000/svg" class="back-button" '
            'onclick="history.back()"><path d="M9.82843 14L27 14C28.1046 14 29 14.8954 29 16C29 17.1046 '
            '28.1046 18 27 18L9.82843 18L17.4142 25.5858C18.1953 26.3668 18.1953 27.6332 17.4142 28.4142C16.6332 '
            '29.1953 15.3668 29.1953 14.5858 28.4142L3.58789 17.4163C3.58132 17.4098 3.5748 17.4032 3.56833 '
            '17.3965C3.38594 17.2097 3.24745 16.9959 3.15286 16.7682C3.05438 16.5317 3 16.2722 3 16C3 15.4569 '
            '3.21649 14.9643 3.56788 14.6039C3.57452 14.5971 3.58121 14.5903 3.58795 14.5836L14.5858 3.58579C15.3668 '
            '2.80474 16.6332 2.80474 17.4142 3.58579C18.1953 4.36683 18.1953 5.63316 17.4142 6.41421L9.82843 14Z" '
            'fill="#2C3137"/></svg>')

# İlerleme (chevron) ikonu — sohbet/snap ana sayfalarındaki düğmelerde
CHEVRON_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none">'
               '<path fill-rule="evenodd" clip-rule="evenodd" '
               'd="M7.93934 19.0607C7.35355 18.4749 7.35355 17.5251 7.93934 16.9393L12.8787 12L7.93934 7.06066C7.35355 '
               '6.47487 7.35355 5.52513 7.93934 4.93934C8.52513 4.35355 9.47487 4.35355 10.0607 4.93934L16.0607 '
               '10.9393C16.6464 11.5251 16.6464 12.4749 16.0607 13.0607L10.0607 19.0607C9.47487 19.6464 8.52513 '
               '19.6464 7.93934 19.0607Z" fill="#1A1A1B"/></svg>')

# Varsayılan mesaj türü ikonları (referans sayfalardan çıkarılamazsa kullanılır)
ICON_ENVELOPE = ('<svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" '
                 'class="icons"><path d="M19.5563 2L21.4445 21.75V22H17.9199L17.4919 17.25H16.082L15.654 22H12.1294V21.75'
                 'L14.0176 2H19.5563ZM17.4667 14L16.9128 7.125H16.6611L16.1072 14H17.4667Z" fill="#2C3137"/><path '
                 'd="M9.98259 2L11.8708 21.75V22H8.34615L7.91815 17.25H6.5083L6.0803 22H2.55566V21.75L4.44386 2H9.98259ZM7.89298 '
                 '14L7.33911 7.125H7.08735L6.53347 14H7.89298Z" fill="#2C3137"/></svg>')

ICON_BUBBLE = ('<svg width="30" height="20" viewBox="0 0 30 20" fill="none" xmlns="http://www.w3.org/2000/svg" '
               'class="icons"><path stroke="#000" stroke-linecap="round" stroke-linejoin="round" '
               'd="M7.5 8.25h9m-9 3H12m-9.75 1.51c0 1.6 1.123 2.994 2.707 3.227 1.129.166 2.27.293 3.423.379.35.026.67.21.865.501L12 '
               '21l2.755-4.133a1.14 1.14 0 0 1 .865-.501 48.172 48.172 0 0 0 3.423-.379c1.584-.233 2.707-1.626 2.707-3.228V6.741c0-1.602-1.123-2.995-2.707-3.228A48.394 '
               '48.394 0 0 0 12 3c-2.392 0-4.744.175-7.043.513C3.373 3.746 2.25 5.14 2.25 6.741v6.018Z"/></svg>')

ICON_ARROW = ('<svg width="30" height="20" viewBox="0 0 30 20" fill="none" xmlns="http://www.w3.org/2000/svg" '
              'class="icons"><path fill-rule="evenodd" clip-rule="evenodd" '
              'd="M8.9 1C8.51 1 8.2 1.31 8.2 1.7V6H6.9V4.5C6.9 3.95 6.45 3.5 5.9 3.5C5.35 3.5 4.9 3.95 4.9 4.5V12.9C4.9 13.45 4.45 13.9 3.9 13.9C3.35 13.9 2.9 '
              '13.45 2.9 12.9V11.15C2.9 10.74 2.56 10.4 2.15 10.4C1.85 10.4 1.59 10.58 1.47 10.84L1.17 11.5C1.05 11.78 1.02 12.09 1.11 12.38L2.26 15.65C2.44 '
              '16.16 2.68 16.66 2.97 17.1C3.97 18.69 5.8 19.65 7.75 19.65H17.15C19.7 19.65 21.75 17.6 21.75 15.05V11.15C21.75 10.87 21.99 10.65 22.28 10.65C22.56 '
              '10.65 22.8 10.87 22.8 11.15V13C22.8 14.38 23.92 15.5 25.3 15.5C26.68 15.5 27.8 14.38 27.8 13V8.15C27.8 6.77 26.68 5.65 25.3 5.65C24.49 5.65 '
              '23.75 6.05 23.27 6.66L22.9 7.13C22.86 7.18 22.81 7.22 22.75 7.26C22.17 7.68 21.35 7.29 21.35 6.58L21.35 1.7C21.35 1.31 21.04 1 20.65 1L8.9 1Z" '
              'fill="#2C3137"/></svg>')

ICON_FALLBACKS = {
    'TEXT': ICON_ENVELOPE,
    'NOTE': ICON_BUBBLE,
    'MEDIA': ICON_ARROW,
    'default': ICON_BUBBLE,
}

# Kaynak arşivlerdeki ana klasör adları
JSON_DIR = 'json'
HTML_DIR = 'html'
CHAT_MEDIA_DIR = 'chat_media'
MEMORIES_DIR = 'memories'

# Birleştirilecek/üretilecek (yeniden oluşturulacak) HTML sayfaları
REGEN_TABLO = ['friends.html', 'story_history.html', 'account_history.html',
               'terms_history.html', 'snapchat_ai.html']
REGEN_MEMORIES = 'memories_history.html'
REGEN_THREAD_MAIN = ['chat_history.html', 'snap_history.html']
REGEN_THREAD_SUB = ['chat_history', 'snap_history']

# Olduğu gibi kopyalanacak (statik) sayfalar
COPY_PAGES = ['index.html', 'faq.html', 'account.html', 'user_profile.html',
              'location_history.html', 'ranking.html', 'bitmoji.html',
              'subscriptions.html', 'cameos_metadata.html',
              'talk_history.html', 'in_app_surveys.html']

# Ana klasör adları
OLDDATA = 'olddata'
NEWDATA = 'newdata'
SYNCEDDATA = 'synceddata'
BACKUPS = 'backups'


# ---------------------------------------------------------------------------
# Yardımcı fonksiyonlar
# ---------------------------------------------------------------------------

def norm(s):
    """Satır sonlarını normalize eder (\\r\\n -> \\n)."""
    return s.replace('\r\n', '\n') if s else s


def read_text(path):
    """Dosya varsa UTF-8 metin olarak okur, yoksa None döner."""
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8-sig') as f:
        return f.read()


def write_text(path, content):
    """Metni UTF-8 ile yazar, satır sonlarını normalize eder."""
    content = norm(content)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)


def write_if_different(path, content):
    """İçerik değişmediyse dosyayı yazmaz (hem zamandan tasarruf hem de
    yedek gereğini azaltır)."""
    content = norm(content)
    old = read_text(path)
    if old == content:
        return False
    write_text(path, content)
    return True


def read_json_file(path):
    """JSON dosyasını okur; hata durumunda boş dict döner."""
    text = read_text(path)
    if not text:
        return {}
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        try:
            return json.loads(text.lstrip('\ufeff'))
        except (ValueError, TypeError):
            return {}


def write_json_file(path, data):
    write_text(path, json.dumps(data, ensure_ascii=False, indent=4))


def esc(v):
    """Değeri HTML içinde güvenli hale getirir; None -> 'null'."""
    if v is None:
        return 'null'
    return html_mod.escape(str(v))


def listdir(path):
    if not os.path.isdir(path):
        return []
    return os.listdir(path)


# ---------------------------------------------------------------------------
# Zaman damgası yardımcıları
# ---------------------------------------------------------------------------

def epoch_micros(created):
    """'YYYY-MM-DD HH:MM:SS UTC' biçimindeki tarihi mikro-saniyeye çevirir.
    Çeviremezse 0 döner."""
    if not created:
        return 0
    s = str(created).strip()
    try:
        s = s.replace(' UTC', '').strip()
        dt = datetime.strptime(s, '%Y-%m-%d %H:%M:%S')
        dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp() * 1_000_000)
    except (ValueError, TypeError):
        return 0


def msg_micros(m):
    """Mesaj kaydının sıralama anahtarı (Created micros veya hesaplanan)."""
    um = m.get('Created(microseconds)')
    if isinstance(um, (int, float)) and um:
        return int(um)
    return epoch_micros(m.get('Created'))


# ---------------------------------------------------------------------------
# JSON birleştirme (genel)
# ---------------------------------------------------------------------------

def merge_lists(a, b, dedup_key):
    """İki listeyi birleştirir. dedup_key verildiyse dict kayıtlar bu alana
    göre ayıklanır; yoksa JSON eşitliğine göre eklenir."""
    out = []
    seen = set()
    for item in a + b:
        if isinstance(item, dict) and dedup_key:
            k = item.get(dedup_key)
            if k is None:
                k = 'c_' + json.dumps(item, sort_keys=True, ensure_ascii=False)
            if k in seen:
                continue
            seen.add(k)
        elif not dedup_key:
            j = json.dumps(item, sort_keys=True, ensure_ascii=False)
            if j in seen:
                continue
            seen.add(j)
        out.append(item)
    return out


def merge_values(a, b):
    """İki değeri toplamsal (silmeden) birleştirir."""
    if isinstance(a, dict) and isinstance(b, dict):
        res = {}
        for k in list(a.keys()) + [k for k in b.keys() if k not in a]:
            if k in a and k in b:
                res[k] = merge_values(a[k], b[k])
            elif k in a:
                res[k] = a[k]
            else:
                res[k] = b[k]
        return res
    if isinstance(a, list) and isinstance(b, list):
        return merge_lists(a, b, None)
    if b is not None:
        return b
    return a


# ---------------------------------------------------------------------------
# Sohbet / Snap (thread) JSON birleştirme
# ---------------------------------------------------------------------------

def merge_thread(a, b):
    """Sohbet/Snap JSON'larını birleştirir. Konuşma anahtarları birleştirilir,
    mesajlar 'Created(microseconds)' sonra 'Created' alanına göre ayıklanır."""
    out = {}
    for conv in list(a.keys()) + [k for k in b.keys() if k not in a]:
        msgs = {}
        for m in (a.get(conv, []) + b.get(conv, [])):
            k = m.get('Created(microseconds)')
            if k is None:
                k = 't:' + str(m.get('Created'))
            else:
                k = 'u:' + str(k)
            msgs.setdefault(k, m)
        out[conv] = sorted(msgs.values(), key=msg_micros, reverse=True)
    return out


# ---------------------------------------------------------------------------
# HTML -> JSON içe aktarma (sohbet/snap alt sayfalarından)
# ---------------------------------------------------------------------------

def parse_card_html(ref, is_snap, self_username):
    """Bir alt sayfanın kartlarından mesajları söker."""
    msgs = []
    card_re = re.compile(
        r'<div style="background:\s*#f2f2f2[^"]*">(.*?)</div>', re.S)
    # Tip etiketini ve içindeki simgeyi yakala
    for cm in card_re.finditer(ref):
        card = cm.group(1)
        # Kaydedildi düğmesi
        is_saved = 'class="saved"' in card
        # Gönderen: ilk h4
        t4 = re.search(r'<h4[^>]*>([^<]*)</h4>', card)
        # İçerik: <p>...</p> (varsa)
        tp = re.search(r'<p>([^<]*)</p>', card)
        # Tip etiketi
        tsp = re.search(r'padding-top:\s*13px;">([^<]+)</span>', card)
        # Tarih: son h6
        th6 = re.search(r'<h6[^>]*>([^<]*)</h6>', card)
        typ = tsp.group(1).strip() if tsp else ''
        date = th6.group(1).strip() if th6 else ''
        frm = t4.group(1).strip() if t4 else ''
        content = None
        if tp and not is_snap:
            raw = tp.group(1)
            if _has_real_content(raw):
                content = raw
        if is_snap:
            m = {'From': frm, 'Media Type': typ, 'Created': date,
                 'Conversation Title': None, 'IsSender': str(frm) == str(self_username),
                 'Created(microseconds)': epoch_micros(date)}
        else:
            m = {'From': frm, 'Media Type': typ, 'Created': date,
                 'Content': content, 'Conversation Title': None,
                 'IsSender': str(frm) == str(self_username),
                 'Created(microseconds)': epoch_micros(date),
                 'IsSaved': is_saved, 'Media IDs': ''}
        if date or typ:
            msgs.append(m)
    return msgs


def _has_real_content(raw):
    if not raw:
        return False
    s = raw.strip()
    if not s:
        return False
    s = s.replace('&nbsp;', '')
    return bool(s)


def extract_subpage_icons(ref):
    """Bir alt sayfadaki tür -> ikon (SVG) eşlemesini çıkarır."""
    icons = {}
    if not ref:
        return icons
    marker = '<div style="background: #f2f2f2'
    idx = ref.find(marker)
    if idx == -1:
        idx = 0
    region = ref[idx:]
    pat = re.compile(
        r'(<svg[^>]*class="icons"[^>]*>.*?</svg>)\s*<span[^>]*padding-top:\s*13px;">([^<]+)</span>', re.S)
    for m in pat.finditer(region):
        typ = m.group(2).strip()
        if typ and typ not in icons:
            icons[typ] = m.group(1)
    return icons


# ---------------------------------------------------------------------------
# Klasör kopyalama (üzerine YAZMADAN)
# ---------------------------------------------------------------------------

def copy_tree(src, dst, label=''):
    """Bir ağacı hedefe kopyalar; hedefte var olan dosyalara DOKUNMAZ."""
    if not os.path.isdir(src):
        return 0
    copied = 0
    skipped = 0
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        target = dst if rel == '.' else os.path.join(dst, rel)
        os.makedirs(target, exist_ok=True)
        for fn in files:
            sp = os.path.join(root, fn)
            dp = os.path.join(target, fn)
            if os.path.exists(dp):
                skipped += 1
                continue
            shutil.copy2(sp, dp)
            copied += 1
    if label:
        print(f'   {label}: {copied} kopyalandı, {skipped} zaten var (atlandı)')
    return copied


def copy_file(src, dst):
    """Tek dosyayı kopyalar; hedefte varsa üzerine yazmaz."""
    if not os.path.isfile(src):
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        return False
    shutil.copy2(src, dst)
    return True


def backup_before_changes(synced_data):
    """synceddata/json ve synceddata/html klasörlerini yedekler."""
    bak_root = os.path.join(synced_data, BACKUPS)
    now = datetime.now().strftime('%Y%m%d_%H%M%S')
    dest = os.path.join(bak_root, now)
    made = []
    for sub in (JSON_DIR, HTML_DIR):
        src = os.path.join(synced_data, sub)
        if os.path.isdir(src):
            copy_tree(src, os.path.join(dest, sub))
            made.append(sub)
    if made:
        print(f'   Yedek oluşturuldu: synceddata/{BACKUPS}/{now} ({", ".join(made)})')
    return dest if made else None


# ---------------------------------------------------------------------------
# HTML üretimi — sayfa şablonları
# ---------------------------------------------------------------------------

def thread_button(key, sub_dir, label):
    return ('<div class="thread-list"><button class="single_chat" '
            f'onclick="window.location.href = \'{sub_dir}/subpage_{key}.html\';">'
            f'{label}: {key}{CHEVRON_SVG}</button></div>')


def chat_card(m, icons):
    saved = '<button class="saved">Saved</button>' if m.get('IsSaved') else ''
    content = m.get('Content')
    if content is not None and _has_real_content(content):
        content_html = f'<p>{esc(content)}</p>'
    else:
        content_html = ''
    typ = m.get('Media Type') or ''
    icon = icons.get(typ, ICON_FALLBACKS.get(typ, ICON_FALLBACKS['default']))
    return ('<div style="background: #f2f2f2; border-radius: 7px; padding: 3px; margin-bottom:4px;">'
            '<span><div style="display: flex; justify-content: space-between;">'
            '<div style="display: flex;">' + saved +
            f'<h4 style="float: left ">{esc(m.get("From"))}</h4></div>'
            '<div>' + icon +
            f'<span style="transform: translate(155px, 9px); left: 50%; position: absolute; '
            f'font-weight: bold; padding-top: 13px;">{esc(typ)}</span></div>'
            '</div><hr style=\'margin-top:-1em\'>' + content_html +
            f'<h6 style="color: gray; display: flex; justify-content: end;">{esc(m.get("Created"))}</h6>'
            '</span></div>')


def snap_card(m, icons):
    typ = m.get('Media Type') or ''
    icon = icons.get(typ, ICON_FALLBACKS.get(typ, ICON_FALLBACKS['default']))
    return ('<div style="background: #f2f2f2; border-radius: 7px; padding: 3px; margin-bottom:4px;">'
            '<div style="display: flex; justify-content: space-between; height:45px; ">'
            f'<h4 style="float: left ">{esc(m.get("From"))}</h4>'
            + icon +
            f'<span style="transform: translate(155px, 9px); left: 50%; position: absolute; '
            f'font-weight: bold; padding-top: 13px;">{esc(typ)}</span>'
            f'<h6 style="color: grey">{esc(m.get("Created"))}</h6>'
            '</div></div>')


def find_ref(html_dirs, rel):
    """Kaynak html klasörleri arasında İLK mevcut dosyayı döner."""
    for d in html_dirs:
        p = os.path.join(d, rel)
        if os.path.isfile(p):
            return p
    return None


def subpage_data(msg_list, is_snap, icons):
    """Tüm mesaj kartlarını üretir (yeni -> eski)."""
    msgs = sorted(msg_list, key=msg_micros, reverse=True)
    if is_snap:
        return ''.join(snap_card(m, icons) for m in msgs)
    return ''.join(chat_card(m, icons) for m in msgs)


# ---------------------------------------------------------------------------
# Sayfa üreticileri
# ---------------------------------------------------------------------------

def build_thread_main(html_dirs, rel, keys, sub_dir, label):
    """chat_history.html / snap_history.html ana sayfalarını üretir."""
    refp = find_ref(html_dirs, rel)
    if not refp:
        print(f'   UYARI: {rel} referansı bulunamadı!')
        return None
    ref = norm(read_text(refp))
    bidx = ref.find('<div style="border: ridge')
    if bidx == -1:
        bidx = ref.find('<div class="rightpanel">')
    prefix = ref[:bidx] if bidx != -1 else ''
    bdx = ref.find('</body>')
    suffix = ref[bdx:] if bdx != -1 else ''
    buttons = ''.join(thread_button(key, sub_dir, label) for key in sorted(keys))
    return prefix + BORDER_OPEN + buttons + BORDER_CLOSE + RIGHTPANEL_CLOSE + suffix


def build_subpage(html_dirs, rel, messages, is_snap, icons, fallback_h1):
    """Bağımsız bir sohbet/snap alt sayfasını üretir."""
    refp = find_ref(html_dirs, rel)
    if refp:
        ref = norm(read_text(refp))
        idx = ref.find('<div style="background: #f2f2f2')
        prefix = ref[:idx] if idx != -1 else ''
        bdx = ref.find('</body>')
        suffix = ref[bdx:] if bdx != -1 else ''
        if idx == -1:
            # Hiç kart yoksa yine de prefix/suffix'i sağlıklı kur
            prefix = ref[:bdx] if bdx != -1 else ref
            suffix = ''
    else:
        prefix = '<html><body><div class="rightpanel">'
        prefix += f'<div style="display: flex">{BACK_SVG}<h1>{esc(fallback_h1)}</h1></div>'
        suffix = '</div></body></html>'
    cards = subpage_data(messages, is_snap, icons)
    return prefix + cards + suffix


def build_memories(html_dirs, rel, records):
    """memories_history.html sayfasını, indirme betiğini bozmadan üretir."""
    refp = find_ref(html_dirs, rel)
    if not refp:
        print(f'   UYARI: {rel} referansı bulunamadı!')
        return None
    ref = norm(read_text(refp))
    # Başlık satırının sonunu bul: <b>Date</b> başlığından sonraki </tr>
    th_idx = ref.find('<tr><th')
    if th_idx == -1:
        print(f'   UYARI: {rel} tablo başlığı bulunamadı!')
        return None
    header_end = ref.find('</tr>', th_idx) + len('</tr>')
    prefix = ref[:header_end]
    tbody_idx = ref.find('</tbody>')
    suffix = ref[tbody_idx:] if tbody_idx != -1 else '</tbody></table></div></body>'
    rows = []
    for r in records:
        url = r.get('Media Download Url') or r.get('Download Link') or ''
        rows.append(
            f'<tr><td>{esc(r.get("Date"))}</td><td>{esc(r.get("Media Type"))}</td>'
            f'<td>{esc(r.get("Location"))}</td>'
            f'<td><span class="require-js-enabled"><a href="#" '
            f'onclick="downloadMemories(\'{esc(url)}\', this, true); return false;" '
            f'style="color: #0099FF; text-decoration: underline;">Download</a></span>'
            f'<noscript><span style="color: #999; font-style: italic;">Requires JavaScript</span>'
            f'</noscript></td></tr>')
    return prefix + ''.join(rows) + suffix


def build_tablo(html_dirs, rel, merged):
    """friends / story / account / terms / snapchat_ai gibi 'h3 bölümlü'
    tablolu sayfaları üretir."""
    refp = find_ref(html_dirs, rel)
    if not refp:
        print(f'   UYARI: {rel} referansı bulunamadı!')
        return None
    ref = norm(read_text(refp))

    # Bölüm ayrıştırma
    h3s = list(re.finditer(r'<h3>[^<]*</h3>', ref))
    segments = []
    for i, m in enumerate(h3s):
        end = h3s[i + 1].start() if i + 1 < len(h3s) else len(ref)
        segments.append((m.group(0), ref[m.start():end]))

    # her JSON anahtarının ilk kaydının alanları (sütun sayısı tespiti)
    def field_count(lst):
        if isinstance(lst, list) and lst and isinstance(lst[0], dict):
            return len(lst[0])
        return 0

    def seg_parts(seg):
        """Bölümden (h3, giriş metni, tablo açılışı, başlık satırı, satırlar) çıkar."""
        end_table = seg.find('</table>')
        body = seg if end_table == -1 else seg[:end_table + len('</table>')]
        h3 = seg[:seg.find('</h3>') + len('</h3>')]
        tstart = body.find('<table')
        tab_open = ''
        header_row = ''
        intro = ''
        if tstart != -1:
            # giriş: h3 ile tablo arasındaki metin
            intro = body[seg.find('</h3>') + len('</h3>'):tstart]
            # başlık satırı: tablo içindeki ilk <tr><th...>...</tr>
            th_start = body.find('<tr><th', tstart)
            if th_start != -1:
                th_end = body.find('</tr>', th_start) + len('</tr>')
                header_row = body[th_start:th_end]
                tab_open = body[tstart:th_start]
            else:
                tab_open = body[tstart:]
        return h3, intro, tab_open, header_row

    def _match_key_rowwise(header_row, ref_rows, keys_info):
        best = None
        best_count = -1
        ncols = header_row.count('<th')
        for key, info in keys_info.items():
            recs = info.get('records')
            if not recs:
                continue
            if field_count(recs) != ncols:
                continue
            gen = {tuple(_rec_values(r)) for r in recs}
            cnt = len(gen & ref_rows) if ref_rows else 0
            if cnt > best_count:
                best_count = cnt
                best = key
        return best

    keys_info = {}
    for key, val in merged.items():
        if not isinstance(val, list):
            continue
        keys_info[key] = {'records': val}

    # Üretilen çıktıyı birleştir
    out_parts = []
    idx = ref.find('<div class="rightpanel">')
    if idx == -1:
        idx = 0
    # Sağ panelin başlangıcından ilk h3' e kadar (giriş kısmı)
    first_h3 = ref.find('<h3>')
    rightpanel = ref[idx:]
    if first_h3 != -1:
        intro_head = rightpanel[:first_h3 - idx] if first_h3 > idx else ''
    else:
        intro_head = rightpanel
    out_parts.append(intro_head)

    used_keys = set()
    for h3tag, seg in segments:
        h3, intro, tab_open, header_row = seg_parts(seg)
        seg_rows = _section_row_tuples(seg)
        key = _match_key_rowwise(header_row, seg_rows, keys_info)
        if key is None:
            out_parts.append(seg)
            continue
        used_keys.add(key)
        recs = keys_info[key]['records']
        header_cells = _header_cells(header_row)
        rows_html = ''.join(_record_rows(r, header_cells, len(recs)) for r in recs)
        out_parts.append(h3tag)
        out_parts.append(intro) if intro else None
        if tab_open:
            out_parts.append(tab_open)
        if header_row:
            out_parts.append(header_row)
        out_parts.append(rows_html)
        out_parts.append('</table>')
        # varsa bölüm sonu fazladan yazıları koru
        end_table = seg.find('</table>')
        if end_table != -1:
            out_parts.append(seg[end_table + len('</table>'):])

    # JSON'da olup HTML'de bölümü olmayan (yeni veri gelen) anahtarlar için
    # otomatik bölüm ekle
    for key, info in keys_info.items():
        if key in used_keys or not info['records']:
            continue
        rec = info['records'][0]
        cols = list(rec.keys())
        header_cells = cols
        th_cells = ''.join(
            '<th style="white-space: nowrap; overflow: hidden;"><b>' + esc(c) + '</b></th>'
            for c in cols)
        header_row = '<tr>' + th_cells + '</tr>'
        rows_html = ''.join(_record_rows(r, header_cells, len(info['records'])) for r in info['records'])
        out_parts.append(f'<h3>{esc(key)}</h3><table style="table-layout: auto;">')
        out_parts.append(header_row)
        out_parts.append(rows_html)
        out_parts.append('</table>')

    bdx = ref.find('</body>')
    body_close = ref[bdx:] if bdx != -1 else '</body>'
    return ''.join(out_parts) + RIGHTPANEL_CLOSE + body_close


def _section_row_tuples(seg):
    """Bir bölümdeki veri satırlarını (satır hücreleri demeti) kümesi olarak döndürür."""
    rows = set()
    trs = list(re.finditer(r'<tr><td>', seg))
    for i, trm in enumerate(trs):
        next_tr = trs[i + 1].start() if i + 1 < len(trs) else len(seg)
        row_html = seg[trm.start():next_tr]
        cells = tuple(html_mod.unescape(c) for c in re.findall(r'<td>(.*?)</td>', row_html))
        if cells:
            rows.add(cells)
    return rows


def _header_cells(header_row):
    return [b for b in re.findall(r'<b>([^<]*)</b>', header_row)]


def _rec_values(rec):
    if isinstance(rec, dict):
        return ['null' if v is None else str(v) for v in rec.values()]
    return []


def _record_rows(rec, header_cells, n):
    vals = _rec_values(rec)
    cells = ''.join(f'<td>{esc(v)}</td>' for v in vals[:len(header_cells)])
    return f'<tr>{cells}</tr>'


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------

def log(msg):
    print(msg)


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    old_data = os.path.join(root, OLDDATA)
    new_data = os.path.join(root, NEWDATA)
    synced_data = os.path.join(root, SYNCEDDATA)

    has_old = os.path.isdir(old_data)
    has_new = os.path.isdir(new_data)
    has_synced = os.path.isdir(os.path.join(synced_data, JSON_DIR))

    if not has_old and not has_new:
        print('HATA: Ne olddata ne de newdata klasörü bulunamadı.')
        print(f'Beklenen klasörler: {OLDDATA}/ ve {NEWDATA}/ (bu programa ait kök dizinde)')
        sys.exit(1)

    if not has_new:
        print('UYARI: newdata klasörü bulunamadı; sadece olddata işleniyor.')
    if not has_old and not has_synced:
        print('HATA: olddata da yok ki arşiv başlatılabilsin. olddata yoksa newdata da aynı anda synceddata da yok.')
        # newdata tek başına AKSİYON 1 gibi çalışabilir
        print('Bilgi: newdata tek başına ilk arşiv olarak kullanılacak.')

    # Hangi eylem?
    if not has_synced:
        print('[1/2] Aksiyon 1: synceddata yok -> olddata + newdata birleştiriliyor.')
        json_sources = []
        if has_new:
            json_sources.append(os.path.join(new_data, JSON_DIR))
        if has_old:
            json_sources.append(os.path.join(old_data, JSON_DIR))
    else:
        print('[2/3] Aksiyon 2: synceddata var -> yalnızca newdata ekleniyor.')
        json_sources = [os.path.join(synced_data, JSON_DIR)]
        if has_new:
            json_sources.append(os.path.join(new_data, JSON_DIR))

    # Medya klasörleri için kaynak sırası
    media_sources = []
    if has_new:
        media_sources.append(new_data)
    if has_old:
        media_sources.append(old_data)
    if has_synced:
        media_sources.append(synced_data)

    # HTML referans sırası (en yeni önce)
    html_dirs = []
    if has_synced:
        html_dirs.append(os.path.join(synced_data, HTML_DIR))
    if has_new:
        html_dirs.append(os.path.join(new_data, HTML_DIR))
    if has_old:
        html_dirs.append(os.path.join(old_data, HTML_DIR))

    # İçe aktarma için yalnızca ORİJİNAL kaynak HTML'ler (synced html yeniden
    # üretildiği için hassasiyet kaybı yaratır; JSON zaten yeterli)
    html_import_dirs = []
    if has_new:
        html_import_dirs.append(os.path.join(new_data, HTML_DIR))
    if has_old:
        html_import_dirs.append(os.path.join(old_data, HTML_DIR))

    # Kullanıcı adı (IsSender tahmini için)
    self_username = None
    for src in json_sources:
        acc = read_json_file(os.path.join(src, 'account.json'))
        if isinstance(acc, dict) and isinstance(acc.get('Basic Information'), dict):
            self_username = acc['Basic Information'].get('Username')
        if self_username:
            break
    if not self_username:
        self_username = ''

    out_json = os.path.join(synced_data, JSON_DIR)
    out_html = os.path.join(synced_data, HTML_DIR)
    os.makedirs(out_json, exist_ok=True)
    os.makedirs(out_html, exist_ok=True)

    # ------------------------------------------------------------------
    # 0) Yedekle (synceddata varsa değişikliklerden önce)
    # ------------------------------------------------------------------
    if has_synced:
        backup_before_changes(synced_data)

    # ------------------------------------------------------------------
    # 1) JSON birleştirme
    # ------------------------------------------------------------------
    print('\nJSON dosyaları birleştiriliyor...')
    all_json_names = set()
    for src in json_sources:
        all_json_names.update(listdir(src))

    merged_thread = {'chat_history.json': {}, 'snap_history.json': {}}
    merged_regular = {}

    for fname in sorted(all_json_names):
        if not fname.endswith('.json'):
            continue
        # Sohbet / Snap özel işlem
        if fname in merged_thread:
            agg = {}
            for src in json_sources:
                data = read_json_file(os.path.join(src, fname))
                if isinstance(data, dict):
                    agg = merge_thread(agg, data)
            merged_thread[fname] = agg
            continue
        agg = {}
        for src in json_sources:
            data = read_json_file(os.path.join(src, fname))
            agg = merge_values(agg, data)
        merged_regular[fname] = agg

    # ------------------------------------------------------------------
    # 2) HTML -> JSON içe aktarma (sohbet ve snap)
    # ------------------------------------------------------------------
    print('\nHTML alt sayfalarından eksik mesajlar birleştiriliyor (uzlaştırma)...')
    for sub in ('chat_history', 'snap_history'):
        own = sub == 'chat_history'
        tag = 'sohbet' if own else 'snap'
        merged = merged_thread['chat_history.json' if own else 'snap_history.json']
        found_pages = {}
        for hd in html_import_dirs:
            subdir = os.path.join(hd, sub)
            for fn in listdir(subdir):
                if fn.startswith('subpage_') and fn.endswith('.html'):
                    key = fn[len('subpage_'):-len('.html')]
                    if key not in found_pages:
                        found_pages[key] = os.path.join(subdir, fn)
        icon_map = {}
        for key, path in found_pages.items():
            ref = read_text(path)
            icon_map.update(extract_subpage_icons(ref))
        cnt = 0
        for key, path in found_pages.items():
            ref = read_text(path)
            msgs = parse_card_html(ref, not own, self_username)
            cur_msgs = merged.get(key, [])
            both = merge_thread({key: cur_msgs}, {key: msgs})
            had = len(cur_msgs)
            after = len(both.get(key, []))
            if after >= had and after > 0:
                merged[key] = both.get(key, [])
            if after > had:
                cnt += after - had
        print(f'   {tag}: {len(found_pages)} sayfa işlendi, {cnt} yeni mesaj HTML den alındı.')

    # ------------------------------------------------------------------
    # 3) Birleştirilmiş JSON'ları yaz
    # ------------------------------------------------------------------
    for fname in ('chat_history.json', 'snap_history.json'):
        write_json_file(os.path.join(out_json, fname), merged_thread[fname])
    for fname, data in merged_regular.items():
        write_json_file(os.path.join(out_json, fname), data)

    chat_dict = merged_thread['chat_history.json']
    snap_dict = merged_thread['snap_history.json']
    print(f'\nSohbet konuşmaları: {len(chat_dict)} | Snap konuşmaları: {len(snap_dict)}')

    # ------------------------------------------------------------------
    # 4) HTML yeniden üretimi
    # ------------------------------------------------------------------
    print('\nHTML sayfaları yeniden üretiliyor...')

    # Ana sayfalar (sohbet / snap listesi)
    for rel in REGEN_THREAD_MAIN:
        is_chat = rel.startswith('chat')
        keys = chat_dict.keys() if is_chat else snap_dict.keys()
        sub_dir = 'chat_history' if is_chat else 'snap_history'
        label = 'Sohbet Geçmişi' if is_chat else 'Snap Geçmişi'
        content = build_thread_main(html_dirs, rel, keys, sub_dir, label)
        if content is not None:
            write_if_different(os.path.join(out_html, rel), content)
            print(f'   {rel} -> {len(keys)} düğme')

    # Alt sayfalar (sohbet / snap mesajları)
    for sub, is_chat in (('chat_history', True), ('snap_history', False)):
        merged = chat_dict if is_chat else snap_dict
        tag = 'sohbet' if is_chat else 'snap'
        for key, msgs in merged.items():
            rel_sub = os.path.join(sub, f'subpage_{key}.html')
            content = build_subpage(html_dirs, rel_sub, msgs, not is_chat,
                                    _collect_icons(html_dirs, sub, key),
                                    f'Sohbet Geçmişi: {key}' if is_chat else f'Snap Geçmişi: {key}')
            write_if_different(os.path.join(out_html, rel_sub), content)
        print(f'   {sub}/ -> {len(merged)} alt sayfa')

    # Tablolu sayfalar
    for rel in REGEN_TABLO:
        stem = rel[:-len('.html')]
        data = merged_regular.get(stem + '.json', {})
        content = build_tablo(html_dirs, rel, data)
        if content is not None:
            write_if_different(os.path.join(out_html, rel), content)
            print(f'   {rel} güncellendi')

    # Anılar
    mem_data = merged_regular.get('memories_history.json', {})
    records = mem_data.get('Saved Media', []) if isinstance(mem_data, dict) else []
    content = build_memories(html_dirs, REGEN_MEMORIES, records)
    if content is not None:
        write_if_different(os.path.join(out_html, REGEN_MEMORIES), content)
        print(f'   {REGEN_MEMORIES} -> {len(records)} kayıt')

    # ------------------------------------------------------------------
    # 5) Statik sayfaların kopyalanması
    # ------------------------------------------------------------------
    print('\nStatik sayfalar kopyalanıyor (üzerine yazılmaz)...')
    for page in COPY_PAGES:
        src = None
        for root_dir in (new_data if has_new else None,
                         old_data if has_old else None,
                         synced_data if has_synced else None):
            if not root_dir:
                continue
            for base in (root_dir, os.path.join(root_dir, HTML_DIR)):
                cand = os.path.join(base, page)
                if os.path.isfile(cand):
                    src = cand
                    break
            if src:
                break
        if src:
            # index.html Snapdragon formatında kök dizinde olmalı (html/ altında değil)
            if page == 'index.html':
                copy_file(src, os.path.join(synced_data, page))
            else:
                copy_file(src, os.path.join(out_html, page))

    # ------------------------------------------------------------------
    # 6) Medya kopyalama
    # ------------------------------------------------------------------
    print('\nMedya dosyaları kopyalanıyor (mevcutlar asla üzerine yazılmaz)...')
    for mdir in (CHAT_MEDIA_DIR, MEMORIES_DIR):
        found = False
        for src in media_sources:
            s = os.path.join(src, mdir)
            if os.path.isdir(s):
                copy_tree(s, os.path.join(synced_data, mdir), label=mdir)
                found = True
        if not found:
            print(f'   {mdir}/ boş ya da eksik (atlandı)')

    # ------------------------------------------------------------------
    # 7) Özet
    # ------------------------------------------------------------------
    n_chat_media = len(listdir(os.path.join(synced_data, CHAT_MEDIA_DIR)))
    n_mem = len(listdir(os.path.join(synced_data, MEMORIES_DIR)))
    n_sub_chat = len(listdir(os.path.join(synced_data, HTML_DIR, 'chat_history')))
    n_sub_snap = len(listdir(os.path.join(synced_data, HTML_DIR, 'snap_history')))
    print('\n===== SENKRONİZASYON ÖZETİ =====')
    print(f'Sohbet konuşması (JSON): {len(chat_dict)}')
    print(f'Snap konuşması (JSON):   {len(snap_dict)}')
    print(f'Sohbet alt sayfaları:      {n_sub_chat}')
    print(f'Snap alt sayfaları:        {n_sub_snap}')
    print(f'chat_media dosyası:        {n_chat_media}')
    print(f'memories dosyası:          {n_mem}')
    print(f'Arşiv konumu:              {synced_data}')
    print('\nTAMAMLANDI.')


def _collect_icons(html_dirs, sub, key):
    """Bir konuşma için mevcut örneklerden mesaj türü ikonlarını toplar."""
    icons = {}
    for hd in html_dirs:
        p = os.path.join(hd, sub, f'subpage_{key}.html')
        ref = read_text(p)
        if ref:
            icons.update(extract_subpage_icons(ref))
    return icons


if __name__ == '__main__':
    main()