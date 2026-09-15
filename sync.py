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

# Rozet renkleri
BADGE_COLORS = {
    'SNAP': '#FFFC00', 'CHAT': '#0099FF', 'MEDIA': '#9B59B6',
    'TEXT': '#95A5A6', 'NOTE': '#2ECC71', 'STATUS': '#E67E22',
}

# ---------------------------------------------------------------------------
# Modern UI — Paylaşılan CSS ve Modal JS
# ---------------------------------------------------------------------------

MODERN_CSS = """<style>
/* --- Modern UI Ekleri --- */
.badge{display:inline-block;padding:2px 8px;border-radius:12px;font-size:11px;
font-weight:600;line-height:1.4;white-space:nowrap}
.media-card{background:#fff;border-radius:12px;box-shadow:0 2px 8px rgba(0,0,0,.08);
overflow:hidden;cursor:pointer;transition:transform .15s,box-shadow .15s}
.media-card:hover{transform:translateY(-2px);box-shadow:0 6px 18px rgba(0,0,0,.14)}
.media-card .thumb{width:100%;height:220px;object-fit:cover;display:block}
.media-card .thumb-vid{width:100%;height:220px;object-fit:cover;display:block}
.media-card .play-icon{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);
width:48px;height:48px;background:rgba(0,0,0,.55);border-radius:50%;display:flex;
align-items:center;justify-content:center}
.media-card .play-icon svg{fill:#fff;width:22px;height:22px;margin-left:3px}
.media-card .meta{padding:8px 10px;font-size:12px;color:#555}
.media-card .meta .date{font-weight:600;color:#333}
.media-card .meta .loc{color:#888;font-size:11px;margin-top:2px}
.gallery-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));
gap:16px;padding:12px 0}
.msg-card{background:#f2f2f2;border-radius:10px;padding:10px 12px;margin-bottom:8px;
box-shadow:0 1px 3px rgba(0,0,0,.06)}
.msg-card .msg-header{display:flex;justify-content:space-between;align-items:center}
.msg-card .msg-header h4{margin:0;font-size:14px}
.msg-card .msg-content{margin:6px 0;font-size:13px;color:#333}
.msg-card .msg-content p{margin:4px 0}
.msg-card .msg-date{font-size:11px;color:#999;text-align:right}
.msg-card .msg-media{margin:8px 0;border-radius:8px;overflow:hidden;max-height:260px}
.msg-card .msg-media img,.msg-card .msg-media video{width:100%;max-height:260px;object-fit:cover;display:block;border-radius:8px}
.tablo-card{background:#fff;border-radius:10px;padding:14px 18px;margin-bottom:10px;
box-shadow:0 1px 4px rgba(0,0,0,.07);border-left:4px solid #0099FF}
.tablo-card .tc-header{display:flex;justify-content:space-between;align-items:center}
.tablo-card .tc-body{margin-top:6px;font-size:13px;color:#444}
.tablo-card .tc-date{font-size:11px;color:#999;margin-top:4px}
/* Veri tabloları: yapıyı değiştirmeden modern görünüm */
.rightpanel table{width:100%;border-collapse:separate;border-spacing:0;
background:#fff;border-radius:10px;overflow:hidden;
box-shadow:0 1px 4px rgba(0,0,0,.07)}
.rightpanel thead{background:#f7f7f7}
.rightpanel table th{background:#f3f3f3;font-weight:600;color:#333;
border-bottom:1px solid #e0e0e0;padding:12px 15px}
.rightpanel table td{border-bottom:1px solid #f0f0f0;padding:11px 15px;font-size:13px}
.rightpanel table tr:last-child td{border-bottom:none}
.rightpanel table tr:hover td{background:#fafafa}
.leftpanel{transition:background .2s}
.leftpanel li{transition:background .15s,border-left .15s;border-left:3px solid transparent}
.leftpanel li:hover{background:#f0f0f0;border-left-color:#FFFC00}
.leftpanel li.active{background:#f3f3f3;border-left-color:#0099FF;font-weight:600}
.leftpanel .ghost{filter:drop-shadow(0 0 6px rgba(255,252,0,.35));
transition:filter .3s}
.leftpanel .ghost:hover{filter:drop-shadow(0 0 12px rgba(255,252,0,.6))}
/* Modal */
.modal-overlay{display:none;position:fixed;top:0;left:0;width:100%;height:100%;
background:rgba(0,0,0,.88);z-index:9999;justify-content:center;align-items:center;
flex-direction:column}
.modal-overlay.active{display:flex}
.modal-content{max-width:90vw;max-height:80vh;position:relative}
.modal-content img,.modal-content video{max-width:90vw;max-height:78vh;border-radius:6px;
object-fit:contain;display:block}
.modal-caption{text-align:center;color:#ccc;font-size:13px;margin-top:10px;min-height:18px}
.modal-close{position:fixed;top:16px;right:24px;color:#fff;font-size:32px;
cursor:pointer;z-index:10000;background:none;border:none;line-height:1}
.modal-close:hover{color:#FFFC00}
.modal-nav{position:fixed;top:50%;transform:translateY(-50%);color:#fff;font-size:40px;
cursor:pointer;z-index:10000;background:none;border:none;padding:16px;
user-select:none;opacity:.7;transition:opacity .15s}
.modal-nav:hover{opacity:1}
.modal-nav.prev{left:8px}
.modal-nav.next{right:8px}
</style>"""

MODAL_JS = """<script>
(function(){
var overlay=document.getElementById('media-modal');
if(!overlay)return;
var content=overlay.querySelector('.modal-content');
var caption=overlay.querySelector('.modal-caption');
var items=Array.from(document.querySelectorAll('[data-modal-src]'));
var idx=0;
function show(i){
  if(i<0||i>=items.length)return;
  idx=i;
  var el=items[i];
  var src=el.getAttribute('data-modal-src');
  var type=el.getAttribute('data-modal-type')||'image';
  var cap=el.getAttribute('data-modal-caption')||'';
  content.innerHTML='';
  if(type==='video'){
    var v=document.createElement('video');
    v.src=src;v.controls=true;v.autoplay=true;
    content.appendChild(v);
  }else{
    var img=document.createElement('img');
    img.src=src;content.appendChild(img);
  }
  caption.textContent=cap;
  overlay.classList.add('active');
}
items.forEach(function(el,i){
  el.addEventListener('click',function(){show(i);});
});
document.querySelector('.modal-close').addEventListener('click',function(){
  overlay.classList.remove('active');content.innerHTML='';
});
document.querySelector('.modal-nav.prev').addEventListener('click',function(){show(idx-1);});
document.querySelector('.modal-nav.next').addEventListener('click',function(){show(idx+1);});
document.addEventListener('keydown',function(e){
  if(!overlay.classList.contains('active'))return;
  if(e.key==='Escape'){overlay.classList.remove('active');content.innerHTML='';}
  if(e.key==='ArrowLeft')show(idx-1);
  if(e.key==='ArrowRight')show(idx+1);
});
overlay.addEventListener('click',function(e){
  if(e.target===overlay){overlay.classList.remove('active');content.innerHTML='';}
});
})();
</script>"""

MODAL_HTML = ('<div id="media-modal" class="modal-overlay">'
              '<button class="modal-close">&times;</button>'
              '<button class="modal-nav prev">&#8249;</button>'
              '<button class="modal-nav next">&#8250;</button>'
              '<div class="modal-content"></div>'
              '<div class="modal-caption"></div></div>')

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
# Medya çözümleme (JSON -> disk dosyası)
# ---------------------------------------------------------------------------

def extract_mid_from_url(url):
    """Snapchat medya URL'sinden mid=<uuid>'yi çıkarır; yoksa None."""
    if not url:
        return None
    m = re.search(r'[?&]mid=([0-9a-fA-F\-]{36})', str(url))
    return m.group(1) if m else None


def memory_file_map(memories_dir):
    """memories/ içindeki dosyaları {uuid: dosya_adı} sözlüğüne çevirir.
    Dosya adı: <tarih>_<uuid>-main.<uzantı> veya <tarih>_<uuid>-overlay.<uzantı>"""
    mapping = {}
    if not memories_dir or not os.path.isdir(memories_dir):
        return mapping
    try:
        for f in os.listdir(memories_dir):
            if '_' not in f:
                continue
            parts = f.split('_')
            if len(parts) < 2:
                continue
            uuid = parts[1]
            for suffix in ('-main', '-overlay'):
                if suffix in uuid:
                    uuid = uuid[:uuid.index(suffix)]
                    break
            # -main önceliklidir (overlay aynı uuid için ikincil kopyadır)
            if '-main' in f or uuid not in mapping:
                mapping[uuid] = f
    except OSError:
        pass
    return mapping


def find_chat_media(media_dir, date_str, media_id):
    """chat_media/ içinde '<date>_<media_id>.<uzantı>' dosyasını arar.
    Uzantı diskten tespit edilir. Bulamazsa farklı dosyaları da dener."""
    if not media_dir or not os.path.isdir(media_dir) or not media_id:
        return None
    if date_str:
        cand = os.path.join(media_dir, f'{date_str}_{media_id}')
        try:
            for f in os.listdir(media_dir):
                if f.startswith(cand + '.'):
                    return f
        except OSError:
            pass
    # tarih bilgisi olmadan da dene
    try:
        for f in os.listdir(media_dir):
            if media_id in f:
                return f
    except OSError:
        pass
    return None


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


def backup_before_changes(synced_data, run_ts, meta):
    """synceddata/json ve synceddata/html klasörlerini yedekler."""
    bak_root = os.path.join(synced_data, BACKUPS)
    dest = os.path.join(bak_root, run_ts)
    made = []
    for sub in (JSON_DIR, HTML_DIR):
        src = os.path.join(synced_data, sub)
        if os.path.isdir(src):
            copy_tree(src, os.path.join(dest, sub))
            made.append(sub)
    if made:
        # Kullanıcı bilgileri yedek içinde ayrıca saklanır
        write_json_file(os.path.join(dest, 'meta.json'), meta)
        print(f'   Yedek oluşturuldu: synceddata/{BACKUPS}/{run_ts} ({", ".join(made)})')
    return dest if made else None


# ---------------------------------------------------------------------------
# Kullanıcı adı karşılaştırma + senkron geçmişi
# ---------------------------------------------------------------------------

def read_username(json_dir):
    """Bir kaynağın json/account.json dosyasındaki kullanıcı adını döner."""
    acc = read_json_file(os.path.join(json_dir, JSON_DIR, 'account.json'))
    if isinstance(acc, dict):
        bi = acc.get('Basic Information')
        if isinstance(bi, dict):
            return bi.get('Username') or None
    return None


def resolve_username(candidates):
    """candidates: [(etiket, kök_dizin), ...]. Kullanıcı adlarını karşılaştırır:
    aynıysa sorunsuz devam eder, farklıysa kullanıcıdan 1/2 seçimi ister.
    Geri döner: (self_username, seçilen_kaynak_kökü veya None, meta)"""
    usernames = {}
    for label, root_dir in candidates:
        usernames[label] = read_username(root_dir)
    meta = {'usernames': usernames, 'conflict': False, 'chosen': None}

    named = []
    for i, (label, root_dir) in enumerate(candidates):
        u = usernames[label]
        if u:
            named.append((i, label, root_dir, u))
    if not named:
        return '', None, meta

    base = named[0][3]
    if all(u == base for _, _, _, u in named):
        meta['chosen'] = base
        return base, named[0][2], meta

    print('\nUYARI: Farklı kullanıcı adları tespit edildi!')
    print('Mevcut kullanıcı bilgileri:')
    for i, label, root_dir, u in named:
        print(f'   [{i + 1}] {u}   ({label})')
    while True:
        try:
            ans = input('Hangi kullanıcı baskın olsun (numara)? ').strip()
        except EOFError:
            ans = ''
        try:
            idx = int(ans) - 1
        except (ValueError, TypeError):
            idx = -1
        chosen = next((c for c in named if c[0] == idx), None)
        if chosen is None:
            print('   Geçersiz seçim; doğru numarayı girin.')
            continue
        _, label, root_dir, u = chosen
        meta['conflict'] = True
        meta['chosen'] = u
        return u, root_dir, meta


def write_backups_index(bak_root, hist):
    """backups/ klasörü için kısa, bağımsız bir HTML geçmiş sayfası üretir."""
    rows = []
    for h in reversed(hist):
        users = ' / '.join(str(u or '-') for u in h.get('usernames', {}).values())
        chosen = h.get('chosen_username') or '-'
        ts = h.get('backup_dir')
        link = f'<a href="{esc(ts)}/" style="color: #0099FF;">aç</a>' if ts else '-'
        rows.append(
            f'<tr><td>{esc(h.get("timestamp"))}</td>'
            f'<td>Aksiyon {h.get("action")}</td>'
            f'<td>{esc(users)}</td>'
            f'<td>{esc(chosen)}</td>'
            f'<td>{h.get("chat_conversations", "-")} sohbet / {h.get("snap_conversations", "-")} snap</td>'
            f'<td>{link}</td></tr>')
    page = ('<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8">'
            '<title>Senkronizasyon Yedek Geçmişi</title>'
            '<style>body{font-family:Arial,sans-serif;margin:30px;color:#333}'
            'h1{font-size:20px}table{border-collapse:collapse;width:100%;margin-top:10px}'
            'th,td{border:1px solid #ddd;padding:8px;text-align:left;font-size:13px}'
            'th{background:#f3f3f3}</style></head><body>'
            '<h1>Senkronizasyon Yedek Geçmişi</h1>'
            '<p>Bu sayfa <b>sync.py</b> aracının çalıştırma/backup kayıtlarını listeler:'
            ' hangi iki hesap birleştirildi, hangisi baskın seçildi ve yedekler.</p>'
            '<table><tr><th>Tarih</th><th>Aksiyon</th><th>Hesap(lar)</th>'
            '<th>Baskın Kullanıcı</th><th>Konuşmalar</th><th>Yedek</th></tr>'
            + ''.join(rows) + '</table></body></html>')
    write_if_different(os.path.join(bak_root, 'index.html'), page)


def save_sync_history(synced_data, run_meta):
    """Çalıştırma kaydını backups/_history.json içine ekler ve backups/index.html'i günceller."""
    bak_root = os.path.join(synced_data, BACKUPS)
    os.makedirs(bak_root, exist_ok=True)
    hist_path = os.path.join(bak_root, '_history.json')
    hist = read_json_file(hist_path)
    if not isinstance(hist, list):
        hist = []
    hist.append(run_meta)
    write_json_file(hist_path, hist)
    write_backups_index(bak_root, hist)


# ---------------------------------------------------------------------------
# HTML üretimi — sayfa şablonları
# ---------------------------------------------------------------------------

def thread_button(key, sub_dir, label):
    return ('<div class="thread-list"><button class="single_chat" '
            f'onclick="window.location.href = \'{sub_dir}/subpage_{key}.html\';">'
            f'{label}: {key}{CHEVRON_SVG}</button></div>')


def _badge(typ):
    """Rozet HTML'i (renkli Media Type etiketi)."""
    t = (typ or 'MESAJ').strip() or 'MESAJ'
    col = BADGE_COLORS.get(t, '#95A5A6')
    fg = '#111' if t in ('SNAP',) else '#fff'
    return f'<span class="badge" style="background:{col};color:{fg};">{esc(t)}</span>'


def _media_thumb_html(m, media_rel_base, media_dir=None):
    """Mesaj medyasını diskten bulup thumbnail HTML üretir (data-modal-src ile)."""
    mid = m.get('Media IDs')
    if not mid:
        return ''
    date_str = ''
    created = m.get('Created')
    if created:
        date_str = str(created)[:10]
    fname = find_chat_media(media_dir, date_str, mid)
    if not fname:
        return ''
    base = media_rel_base or ''
    if base and not base.endswith('/'):
        base += '/'
    src = base + fname
    is_img = fname.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp'))
    data_type = 'image' if is_img else 'video'
    cap = f'{m.get("From", "")} - {m.get("Created", "")}'.strip(' -')
    if is_img:
        return (f'<div class="msg-media"><img loading="lazy" src="{esc(src)}" '
                f'data-modal-src="{esc(src)}" data-modal-type="image" '
                f'data-modal-caption="{esc(cap)}" alt="medya"></div>')
    return (f'<div class="msg-media"><video loading="lazy" '
            f'data-modal-src="{esc(src)}" data-modal-type="video" '
            f'data-modal-caption="{esc(cap)}" preload="metadata" muted>'
            f'<source src="{esc(src)}"></video></div>')


def chat_card(m, icons, media_rel_base='', media_dir=None):
    saved = '<button class="saved">Saved</button>' if m.get('IsSaved') else ''
    content = m.get('Content')
    if content is not None and _has_real_content(content):
        content_html = f'<p>{esc(content)}</p>'
    else:
        content_html = ''
    typ = m.get('Media Type') or ''
    badge = _badge(typ)
    media_html = _media_thumb_html(m, media_rel_base, media_dir)
    return ('<div class="msg-card">'
            '<div class="msg-header">'
            '<div style="display:flex;align-items:center;">' + saved +
            f'<h4 style="margin-left:6px;">{esc(m.get("From"))}</h4></div>'
            '<div style="display:flex;align-items:center;gap:8px;">' + badge + '</div>'
            '</div><div class="msg-content">' + content_html + '</div>'
            + media_html +
            f'<div class="msg-date">{esc(m.get("Created"))}</div></div>')


def snap_card(m, icons, media_rel_base='', media_dir=None):
    typ = m.get('Media Type') or ''
    badge = _badge(typ)
    media_html = _media_thumb_html(m, media_rel_base, media_dir)
    return ('<div class="msg-card">'
            '<div class="msg-header">'
            f'<h4>{esc(m.get("From"))}</h4>'
            + badge +
            '</div>' + media_html +
            f'<div class="msg-date">{esc(m.get("Created"))}</div></div>')


def find_ref(html_dirs, rel):
    """Kaynak html klasörleri arasında İLK mevcut dosyayı döner."""
    for d in html_dirs:
        p = os.path.join(d, rel)
        if os.path.isfile(p):
            return p
    return None


def subpage_data(msg_list, is_snap, icons, media_rel_base='', media_dir=None):
    """Tüm mesaj kartlarını üretir (yeni -> eski)."""
    msgs = sorted(msg_list, key=msg_micros, reverse=True)
    if is_snap:
        return ''.join(snap_card(m, icons, media_rel_base, media_dir) for m in msgs)
    return ''.join(chat_card(m, icons, media_rel_base, media_dir) for m in msgs)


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
    return prefix + MODERN_CSS + BORDER_OPEN + buttons + BORDER_CLOSE + RIGHTPANEL_CLOSE + suffix


def build_subpage(html_dirs, rel, messages, is_snap, icons, fallback_h1,
                  media_rel_base='', media_dir=None):
    """Bağımsız bir sohbet/snap alt sayfasını üretir (modern UI)."""
    refp = find_ref(html_dirs, rel)
    if refp:
        ref = norm(read_text(refp))
        idx = ref.find('<div style="background: #f2f2f2')
        prefix = ref[:idx] if idx != -1 else ''
        bdx = ref.find('</body>')
        suffix = ref[bdx:] if bdx != -1 else ''
        if idx == -1:
            prefix = ref[:bdx] if bdx != -1 else ref
            suffix = ''
    else:
        prefix = '<html><body><div class="rightpanel">'
        prefix += f'<div style="display: flex">{BACK_SVG}<h1>{esc(fallback_h1)}</h1></div>'
        suffix = '</div></body></html>'
    cards = subpage_data(messages, is_snap, icons, media_rel_base, media_dir)
    body_close_idx = suffix.find('</body>') if suffix else -1
    if body_close_idx != -1:
        pre_body = suffix[:body_close_idx]
        post_body = suffix[body_close_idx:]
    else:
        pre_body = suffix
        post_body = '</body></html>'
    return prefix + MODERN_CSS + cards + MODAL_HTML + pre_body + MODAL_JS + post_body


def _mem_card(r, fname, memories_rel_base):
    """Tek bir anı galeri kartı üretir."""
    src = f'{memories_rel_base}/{fname}'
    is_vid = fname.lower().endswith('.mp4')
    data_type = 'video' if is_vid else 'image'
    date = r.get('Date', '')
    location = r.get('Location', '')
    media_type = r.get('Media Type', '')
    cap_parts = [p for p in [date, media_type, location] if p]
    cap = ' | '.join(cap_parts)
    if is_vid:
        media_content = (f'<div style="position:relative;">'
                         f'<video class="thumb-vid" src="{esc(src)}" preload="metadata" muted></video>'
                         f'<div class="play-icon"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg></div>'
                         f'</div>')
    else:
        media_content = f'<img class="thumb" src="{esc(src)}" loading="lazy" alt="anı">'
    return (
        f'<div class="media-card" data-modal-src="{esc(src)}" '
        f'data-modal-type="{data_type}" data-modal-caption="{esc(cap)}">'
        + media_content +
        '<div class="meta">'
        f'<div class="date">{esc(date)}</div>'
        f'<div class="loc">{esc(location)}</div>'
        f'<div class="loc">{esc(media_type)}</div>'
        '</div></div>')


def build_memories(html_dirs, rel, records, memories_rel_base='../memories',
                   memories_dir=None):
    """memories_history.html — galeri grid + modal."""
    refp = find_ref(html_dirs, rel)
    if not refp:
        print(f'   UYARI: {rel} referansı bulunamadı!')
        return None
    ref = norm(read_text(refp))
    # Prefix: head + leftpanel + rightpanel açılışı + h1 + açıklama, indirme
    # betiğinin hemen öncesine kadar (eski tablo/indirme kısmı atılır).
    rp_idx = ref.find('class="rightpanel">')
    if rp_idx == -1:
        rp_idx = 0
    script_idx = ref.find('<script>', rp_idx)
    if script_idx == -1:
        script_idx = ref.find('<div id=', rp_idx)
    prefix = ref[:script_idx] if script_idx != -1 else ref

    # Tail: Snapchat çıktısında nav-betigi </body>'den SONRA gelir.
    # Bu yüzden kuyruğu </body>'den itibaren al (nav betiği + </html>).
    tail_idx = ref.rfind('</body>')
    tail = ref[tail_idx:] if tail_idx != -1 else '\n</body></html>'

    # Medya dosya eşlemesi
    media_map = memory_file_map(memories_dir) if memories_dir else {}

    # İlk geçiş: mid üzerinden eşleme (mevcut mantık)
    used_files = set()
    unmatched_recs = []
    cards = []
    for r in records:
        url = r.get('Media Download Url') or r.get('Download Link') or ''
        mid = extract_mid_from_url(url)
        fname = media_map.get(mid) if mid else None
        if not fname:
            unmatched_recs.append(r)
            continue
        used_files.add(fname)
        cards.append(_mem_card(r, fname, memories_rel_base))

    # İkinci geçiş: mid'siz kayıtları tarih + tür bazında dosyayla eşle
    # (Snapchat dışa aktarımında URL boş olabiliyor ama dosya diskte var)
    if unmatched_recs and memories_dir:
        # Eşlenmemiş dosyaları topla
        avail_files = [f for f in media_map.values() if f not in used_files]

        # Tarih grubuna göre organize et
        from collections import defaultdict
        rec_by_date = defaultdict(list)
        for r in unmatched_recs:
            d = str(r.get('Date', ''))[:10]
            rec_by_date[d].append(r)

        avail_by_date = defaultdict(list)
        for f in avail_files:
            d = f.split('_')[0] if '_' in f else ''
            avail_by_date[d].append(f)

# Her tarih grubunda sıralı eşle (uuid yok; gün-içi eşleme keyfi).
        # mid'li kayıtlar dosyalarını 1. geçişte ALDIĞI için kalanlar yalnızca
        # url'siz kayıtlarla gerçek dosyalar arasındadır.
        for d, drecs in rec_by_date.items():
            dfiles = sorted(avail_by_date.get(d, []))
            if not dfiles:
                continue

            sorted_recs = sorted(drecs, key=lambda r: str(r.get('Date', '')))
            for r, fname in zip(sorted_recs, dfiles):
                used_files.add(fname)
                cards.append(_mem_card(r, fname, memories_rel_base))

    gallery = '<div class="gallery-grid">' + ''.join(cards) + '</div>'
    return prefix + MODERN_CSS + gallery + MODAL_HTML + RIGHTPANEL_CLOSE + MODAL_JS + tail


def build_tablo(html_dirs, rel, merged):
    """friends / story / account / terms / snapchat_ai gibi 'h3 bölümlü'
    tablolu sayfaları üretir."""
    refp = find_ref(html_dirs, rel)
    if not refp:
        print(f'   UYARI: {rel} referansı bulunamadı!')
        return None
    ref = norm(read_text(refp))
    is_ai = rel.startswith('snapchat_ai')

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
    # Sayfa kabuğu korunur: <!DOCTYPE>, <head><style>, <div class="leftpanel">
    # menüsü ve sağ panelin açılışı ile h1/açıklama kısmı.
    rp_idx = ref.find('<div class="rightpanel">')
    if rp_idx == -1:
        rp_idx = 0
    first_h3 = ref.find('<h3>', rp_idx)
    out_parts = [ref[:rp_idx], MODERN_CSS]
    if first_h3 != -1:
        out_parts.append(ref[rp_idx:first_h3])
    else:
        out_parts.append(ref[rp_idx:])

    used_keys = set()
    last_seg = len(segments) - 1
    for i, (h3tag, seg) in enumerate(segments):
        h3, intro, tab_open, header_row = seg_parts(seg)
        seg_rows = _section_row_tuples(seg)
        key = _match_key_rowwise(header_row, seg_rows, keys_info)
        if key is None:
            if i != last_seg:
                out_parts.append(seg)
            else:
                # Son bölüm eşleşmese bile kuyruk (</div></body><script>…)
                # 'suffix' tarafından eklenecek; bölümü tablosuyla birlikte koru.
                t = seg.find('</table>')
                out_parts.append(seg if t == -1 else seg[:t + len('</table>')])
            continue
        used_keys.add(key)
        recs = keys_info[key]['records']
        header_cells = _header_cells(header_row)
        if is_ai:
            out_parts.append(h3tag)
            out_parts.append(intro) if intro else None
            out_parts.append(_snapchat_ai_cards(recs))
            if i != last_seg:
                end_table = seg.find('</table>')
                if end_table != -1:
                    out_parts.append(seg[end_table + len('</table>'):])
            continue
        rows_html = ''.join(_record_rows(r, header_cells, len(recs)) for r in recs)
        out_parts.append(h3tag)
        out_parts.append(intro) if intro else None
        if tab_open:
            out_parts.append(tab_open)
        if header_row:
            out_parts.append(header_row)
        out_parts.append(rows_html)
        out_parts.append('</table>')
        # Bölüm sonu fazladan yazıları koru (yalnızca son bölüm değilse;
        # son bölümün kuyruğu = </div></body><script>…</html>, onu 'suffix'
        # zaten ekliyor, tekrarlanmaması için burada atlanır)
        if i != last_seg:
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
        if is_ai:
            out_parts.append(f'<h3>{esc(key)}</h3>')
            out_parts.append(_snapchat_ai_cards(info['records']))
            continue
        rows_html = ''.join(_record_rows(r, header_cells, len(info['records'])) for r in info['records'])
        out_parts.append(f'<h3>{esc(key)}</h3><table style="table-layout: auto;">')
        out_parts.append(header_row)
        out_parts.append(rows_html)
        out_parts.append('</table>')

    # Sondaki kabuk: son </table>'den sonrası (</div></body> + script + 
    # </html>) aynen korunur; script iki kez yazılmaz.
    tables = list(re.finditer(r'</table>', ref))
    if tables:
        suffix = ref[tables[-1].end():]
    else:
        bdx = ref.rfind('</body>')
        suffix = ref[bdx:] if bdx != -1 else '</body>'
    return ''.join(out_parts) + suffix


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


CAMERA_SVG = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" '
              'stroke="#666" stroke-width="1.8" style="flex:none;">'
              '<rect x="3" y="7" width="18" height="13" rx="2"/>'
              '<circle cx="12" cy="13" r="3.5"/>'
              '<path d="M8 7l1.5-2.5h5L16 7"/></svg>')


def _snapchat_ai_cards(recs):
    """My AI kayıtlarını modern kart olarak üretir (Type rozeti + içerik)."""
    cards = []
    for r in recs:
        typ = (r.get('Type') or '').strip()
        content = r.get('Content') or ''
        ts = r.get('Timestamp') or ''
        ip = r.get('IP Address')
        badge = _badge(typ)
        if typ == 'SNAP':
            if content and content.startswith('snap_'):
                body = ('<div style="display:flex;align-items:center;gap:8px;">'
                        + CAMERA_SVG +
                        f'<span style="font-style:italic;font-family:monospace;'
                        f'color:#333;">{esc(content)}</span></div>'
                        '<div style="color:#999;font-size:11px;margin-top:4px;">'
                        '(medya dosyası arşivde mevcut değil)</div>')
            else:
                body = ('<div style="display:flex;align-items:center;gap:8px;color:#777;">'
                        + CAMERA_SVG + 'Görsel içeriği yok</div>')
        else:
            body = f'<div style="white-space:pre-wrap;">{esc(content)}</div>'
        ip_html = f'<div class="tc-date">IP: {esc(ip)}</div>' if ip else ''
        cards.append(
            '<div class="tablo-card"><div class="tc-header">' + badge +
            f'<span class="tc-date">{esc(ts)}</span></div>'
            '<div class="tc-body">' + body + '</div>' + ip_html + '</div>')
    return ''.join(cards)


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

    # Kullanıcı adı karşılaştırması (IsSender tahmini + hangi hesap baskın)
    account_sources = []
    if has_synced:
        account_sources.append(('synceddata', synced_data))
    if has_new:
        account_sources.append(('newdata', new_data))
    if has_old and not has_synced:
        account_sources.append(('olddata', old_data))
    action = 1 if not has_synced else 2
    run_ts_now = datetime.now()
    run_ts = run_ts_now.strftime('%Y%m%d_%H%M%S')
    self_username, dominant_root, user_meta = resolve_username(account_sources)
    if not self_username:
        self_username = ''
    if user_meta['conflict']:
        print(f'   Seçilen baskın kullanıcı: {self_username}')
    else:
        print(f'   Kullanıcı adı: {self_username}')

    out_json = os.path.join(synced_data, JSON_DIR)
    out_html = os.path.join(synced_data, HTML_DIR)
    os.makedirs(out_json, exist_ok=True)
    os.makedirs(out_html, exist_ok=True)

    # ------------------------------------------------------------------
    # 0) Yedekle (synceddata varsa değişikliklerden önce)
    # ------------------------------------------------------------------
    bak_meta = {
        'timestamp': run_ts_now.strftime('%Y-%m-%d %H:%M:%S'),
        'action': action,
        'sources': [label for label, _ in account_sources],
        **user_meta,
    }
    backup_dir = None
    if has_synced:
        backup_dir = backup_before_changes(synced_data, run_ts, bak_meta)
        if backup_dir:
            backup_dir = run_ts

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
    # Farklı kullanıcılar vardıysa kullanıcının seçtiği hesabın bilgileri
    # (account.json) baskın olsun (scalar alanlar seçilen kaynaktan gelir).
    if dominant_root is not None:
        dom_acc = read_json_file(os.path.join(dominant_root, JSON_DIR, 'account.json'))
        if dom_acc:
            merged_regular['account.json'] = merge_values(
                merged_regular.get('account.json', {}), dom_acc)

    for fname in ('chat_history.json', 'snap_history.json'):
        write_json_file(os.path.join(out_json, fname), merged_thread[fname])
    for fname, data in merged_regular.items():
        write_json_file(os.path.join(out_json, fname), data)

    chat_dict = merged_thread['chat_history.json']
    snap_dict = merged_thread['snap_history.json']
    print(f'\nSohbet konuşmaları: {len(chat_dict)} | Snap konuşmaları: {len(snap_dict)}')

    # ------------------------------------------------------------------
    # 4) Medya kopyalama (HTML üretiminden ÖNCE — thumbnaller ve galeri
    #    güncel dosyaları görsün; yeni gelen anı/medya dosyaları önce
    #    synceddata klasörlerine kopyalanır, sonra HTML onlara göre üretilir)
    # ------------------------------------------------------------------
    print('\nMedya dosyaları kopyalanıyor (mevcutlar asla üzerine yazılmaz)...')
    for mdir in (CHAT_MEDIA_DIR, MEMORIES_DIR):
        for src in media_sources:
            s = os.path.join(src, mdir)
            if os.path.isdir(s):
                copy_tree(s, os.path.join(synced_data, mdir), label=mdir)

    # ------------------------------------------------------------------
    # 5) HTML yeniden üretimi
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
    # Medya klasörleri (subpage'lerden göreceli yollar ve disk yolları)
    chat_media_rel = '../../chat_media'
    snap_media_rel = '../../snap_media'  # snap_media yoksa kullanılmaz
    synced_chat_media = os.path.join(synced_data, CHAT_MEDIA_DIR) if has_synced else None
    new_chat_media = os.path.join(new_data, CHAT_MEDIA_DIR) if has_new else None
    old_chat_media = os.path.join(old_data, CHAT_MEDIA_DIR) if has_old else None
    disk_chat_media = synced_chat_media or new_chat_media or old_chat_media

    for sub, is_chat in (('chat_history', True), ('snap_history', False)):
        merged = chat_dict if is_chat else snap_dict
        tag = 'sohbet' if is_chat else 'snap'
        media_base = chat_media_rel if is_chat else chat_media_rel
        sub_ref = html_import_dirs if html_import_dirs else html_dirs
        for key, msgs in merged.items():
            rel_sub = os.path.join(sub, f'subpage_{key}.html')
            content = build_subpage(sub_ref, rel_sub, msgs, not is_chat,
                                    _collect_icons(sub_ref, sub, key),
                                    f'Sohbet Geçmişi: {key}' if is_chat else f'Snap Geçmişi: {key}',
                                    media_rel_base=media_base, media_dir=disk_chat_media)
            write_if_different(os.path.join(out_html, rel_sub), content)
        print(f'   {sub}/ -> {len(merged)} alt sayfa')

    # Tablolu sayfalar (referans hep ORİJİNAL indirmeden alınır; synceddata
    # içindeki yeniden üretilmiş sayfa kabuk kaybına uğramış olabilir)
    tablo_ref = html_import_dirs if html_import_dirs else html_dirs
    for rel in REGEN_TABLO:
        stem = rel[:-len('.html')]
        data = merged_regular.get(stem + '.json', {})
        content = build_tablo(tablo_ref, rel, data)
        if content is not None:
            write_if_different(os.path.join(out_html, rel), content)
            print(f'   {rel} güncellendi')

    # Anılar
    mem_data = merged_regular.get('memories_history.json', {})
    records = mem_data.get('Saved Media', []) if isinstance(mem_data, dict) else []
    # Anı medya klasörü (synceddata/memories)
    synced_mem = os.path.join(synced_data, MEMORIES_DIR) if has_synced else None
    new_mem = os.path.join(new_data, MEMORIES_DIR) if has_new else None
    old_mem = os.path.join(old_data, MEMORIES_DIR) if has_old else None
    disk_memories = synced_mem or new_mem or old_mem
    mem_ref = html_import_dirs if html_import_dirs else html_dirs
    content = build_memories(mem_ref, REGEN_MEMORIES, records,
                             memories_rel_base='../memories',
                             memories_dir=disk_memories)
    if content is not None:
        write_if_different(os.path.join(out_html, REGEN_MEMORIES), content)
        print(f'   {REGEN_MEMORIES} -> {len(records)} kayıt')

    # ------------------------------------------------------------------
    # 6) Statik sayfaların kopyalanması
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
    # 7) Özet
    # ------------------------------------------------------------------
    n_chat_media = len(listdir(os.path.join(synced_data, CHAT_MEDIA_DIR)))
    n_mem = len(listdir(os.path.join(synced_data, MEMORIES_DIR)))
    n_sub_chat = len(listdir(os.path.join(synced_data, HTML_DIR, 'chat_history')))
    n_sub_snap = len(listdir(os.path.join(synced_data, HTML_DIR, 'snap_history')))
    print('\n===== SENKRONİZASYON ÖZETİ =====')
    print(f'Kullanıcı:                   {self_username}')
    if user_meta['conflict']:
        print(f'  (Baskın seçim yapıldı:     {self_username})')
    print(f'Sohbet konuşması (JSON):    {len(chat_dict)}')
    print(f'Snap konuşması (JSON):      {len(snap_dict)}')
    print(f'Sohbet alt sayfaları:        {n_sub_chat}')
    print(f'Snap alt sayfaları:          {n_sub_snap}')
    print(f'chat_media dosyası:          {n_chat_media}')
    print(f'memories dosyası:            {n_mem}')
    print(f'Arşiv konumu:                {synced_data}')

    # ------------------------------------------------------------------
    # 8) Senkronizasyon geçmişi + backup/index.html
    # ------------------------------------------------------------------
    run_meta = {
        'timestamp': run_ts_now.strftime('%Y-%m-%d %H:%M:%S'),
        'action': action,
        'sources': [label for label, _ in account_sources],
        'usernames': user_meta['usernames'],
        'conflict': user_meta['conflict'],
        'chosen_username': user_meta.get('chosen'),
        'chosen_source': next((l for l, _ in account_sources
                               if read_username(_) == user_meta.get('chosen')), None),
        'backup_dir': backup_dir,
        'chat_conversations': len(chat_dict),
        'snap_conversations': len(snap_dict),
        'chat_subpages': n_sub_chat,
        'snap_subpages': n_sub_snap,
        'chat_media': n_chat_media,
        'memories': n_mem,
    }
    save_sync_history(synced_data, run_meta)
    print(f'Geçmiş kaydı:                synceddata/{BACKUPS}/index.html')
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