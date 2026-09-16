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

import atexit
import html as html_mod
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime, timezone

# ZIP kaynakları açılırken oluşturulan geçici klasörler; program çıkarken
# otomatik temizlenir (neredeyse her senaryoda).
_TEMP_DIRS = []


def _cleanup_temp_dirs():
    for td in _TEMP_DIRS:
        shutil.rmtree(td, ignore_errors=True)
    _TEMP_DIRS.clear()


atexit.register(_cleanup_temp_dirs)

# ---------------------------------------------------------------------------
# Sabitler
# ---------------------------------------------------------------------------
GHOST_SVG_INLINE = (
    '<svg width="{size}" height="{size}" viewBox="0 0 500 500" fill="none" xmlns="http://www.w3.org/2000/svg" style="display:block;flex-shrink:0;">'
    '<path fill="#fff" d="M417.93,340.71c-60.61-29.34-70.27-74.64-70.7-78-.52-4.07-1.11-7.27,3.38-11.41,4.33-4,23.54-15.89,28.87-19.61,8.81-6.16,12.69-12.31,9.83-19.87-2-5.23-6.87-7.2-12-7.2a22.3,22.3,0,0,0-4.81.54c-9.68,2.1-19.08,6.95-24.52,8.26a8.56,8.56,0,0,1-2,.27c-2.9,0-4-1.29-3.72-4.78.68-10.58,2.12-31.23.45-50.52-2.29-26.54-10.85-39.69-21-51.32C316.8,101.43,294,77.2,250,77.2S183.23,101.43,178.35,107c-10.18,11.63-18.73,24.78-21,51.32-1.67,19.29-.17,39.93.45,50.52.2,3.32-.82,4.78-3.72,4.78a8.64,8.64,0,0,1-2-.27c-5.43-1.31-14.83-6.16-24.51-8.26a22.3,22.3,0,0,0-4.81-.54c-5.15,0-10,2-12,7.2-2.86,7.56,1,13.71,9.84,19.87,5.33,3.72,24.54,15.6,28.87,19.61,4.48,4.14,3.9,7.34,3.38,11.41-.43,3.41-10.1,48.71-70.7,78-3.55,1.72-9.59,5.36,1.06,11.24,16.72,9.24,27.85,8.25,36.5,13.82,7.34,4.73,3,14.93,8.34,18.61,6.56,4.53,25.95-.32,51,7.95,21,6.92,33.76,26.47,71,26.47s50.37-19.64,71-26.47c25-8.27,44.43-3.42,51-7.95,5.33-3.68,1-13.88,8.34-18.61,8.65-5.57,19.77-4.58,36.5-13.82C427.52,346.07,421.48,342.43,417.93,340.71Z"/>'
    '<path fill="#000" d="M444.3,337.26c-2.72-7.4-7.9-11.36-13.8-14.64-1.11-.65-2.13-1.17-3-1.57-1.76-.91-3.56-1.79-5.35-2.72-18.39-9.75-32.75-22.05-42.71-36.63a83.06,83.06,0,0,1-7.33-13c-.85-2.43-.81-3.81-.2-5.07a8.25,8.25,0,0,1,2.35-2.45c3.16-2.09,6.42-4.21,8.63-5.64,3.94-2.55,7.06-4.57,9.07-6,7.55-5.28,12.83-10.89,16.13-17.16A34.17,34.17,0,0,0,409.78,204c-5-13.16-17.43-21.33-32.49-21.33a44.75,44.75,0,0,0-9.45,1c-.83.18-1.66.37-2.47.58.14-9-.06-18.5-.86-27.85-2.84-32.87-14.35-50.1-26.35-63.84A105,105,0,0,0,311.37,71C293.16,60.6,272.51,55.32,250,55.32S206.94,60.6,188.71,71a104.62,104.62,0,0,0-26.84,21.6c-12,13.74-23.51,31-26.35,63.84-.8,9.35-1,18.9-.87,27.85-.81-.21-1.63-.4-2.46-.58a44.75,44.75,0,0,0-9.45-1c-15.07,0-27.52,8.17-32.5,21.33a34.21,34.21,0,0,0,1.65,28.41c3.31,6.27,8.59,11.88,16.14,17.16,2,1.4,5.13,3.42,9.07,6,2.13,1.38,5.24,3.4,8.29,5.42a8.9,8.9,0,0,1,2.66,2.67c.64,1.31.66,2.72-.29,5.32a82.29,82.29,0,0,1-7.21,12.73c-9.74,14.25-23.68,26.33-41.48,36-9.43,5-19.23,8.34-23.37,19.59-3.12,8.49-1.08,18.15,6.85,26.29h0a39.63,39.63,0,0,0,10,7.57,108.35,108.35,0,0,0,24.47,9.79,16.16,16.16,0,0,1,4.94,2.21c2.89,2.53,2.48,6.34,6.33,11.92a27.8,27.8,0,0,0,7.24,7.36c8.08,5.58,17.16,5.93,26.78,6.3,8.69.33,18.54.71,29.79,4.42,4.66,1.54,9.5,4.52,15.11,8,13.47,8.28,31.91,19.61,62.77,19.61s49.43-11.39,63-19.7c5.57-3.42,10.38-6.37,14.91-7.87,11.25-3.72,21.1-4.09,29.79-4.42,9.62-.37,18.7-.72,26.78-6.3a27.89,27.89,0,0,0,8.24-9c2.77-4.71,2.7-8,5.3-10.3a15.32,15.32,0,0,1,4.64-2.12,108.76,108.76,0,0,0,24.8-9.88A39,39,0,0,0,437.94,363l.1-.12C445.48,354.92,447.35,345.54,444.3,337.26ZM416.87,352c-16.73,9.24-27.85,8.25-36.5,13.82-7.35,4.73-3,14.93-8.34,18.61-6.56,4.53-25.95-.32-51,7.95-20.66,6.83-33.84,26.47-71,26.47S200,399.25,179,392.33c-25-8.27-44.43-3.42-51-7.95-5.33-3.68-1-13.88-8.34-18.61C111,360.2,99.88,361.19,83.16,352c-10.65-5.88-4.61-9.52-1.06-11.24,60.6-29.34,70.27-74.64,70.7-78,.52-4.07,1.1-7.27-3.38-11.41-4.33-4-23.54-15.89-28.87-19.61-8.82-6.16-12.7-12.31-9.84-19.87,2-5.23,6.88-7.2,12-7.2a22.3,22.3,0,0,1,4.81.54c9.68,2.1,19.08,6.95,24.51,8.26a8.64,8.64,0,0,0,2,.27c2.9,0,3.92-1.46,3.72-4.78-.62-10.59-2.12-31.23-.45-50.52,2.29-26.54,10.84-39.69,21-51.32,4.88-5.59,27.81-29.82,71.66-29.82S316.8,101.43,321.68,107c10.17,11.63,18.73,24.78,21,51.32,1.67,19.29.23,39.94-.45,50.52-.23,3.49.82,4.78,3.72,4.78a8.56,8.56,0,0,0,2-.27c5.44-1.31,14.84-6.16,24.52-8.26a22.3,22.3,0,0,1,4.81-.54c5.15,0,10,2,12,7.2,2.86,7.56-1,13.71-9.83,19.87-5.33,3.72-24.54,15.6-28.87,19.61-4.49,4.14-3.9,7.34-3.38,11.41.43,3.41,10.09,48.71,70.7,78C421.48,342.43,427.52,346.07,416.87,352Z"/>'
    '</svg>'
)

def make_top_nav(home_href='../index.html'):
    """Tüm sayfalarda sol menü yerine ana sayfaya dönmeyi sağlayan üst bar."""
    svg = GHOST_SVG_INLINE.format(size=24)
    return (
        f'<div class="top-nav">'
        f'<a href="{home_href}" class="home-ghost-btn" title="Ana Menüye Dön">'
        f'{svg}'
        f'<span class="home-ghost-text">Ana Menü</span>'
        f'</a>'
        f'</div>'
    )


def clean_html_page(html, home_href='../index.html'):
    """Sayfadaki sol paneli ve eski sol panel navigasyon betiklerini temizler,
    üst kısma ana sayfaya dönme hayalet logosunu ekler."""
    if not html:
        return html
    # Sol paneli tamamen kaldır
    html = re.sub(r'<div class="leftpanel">.*?</ul>\s*</div>', '', html, flags=re.S)
    if '<div class="leftpanel">' in html:
        html = re.sub(r'<div class="leftpanel">.*?</div>', '', html, flags=re.S)

    # Sol panel JS navigasyonunu temizle
    html = re.sub(r'<script>\s*(const|var)\s+navigationItems\s*=[\s\S]*?</script>', '', html)

    # Üst gezinti butonunu (Ana Menü) ekle (yoksa)
    if 'class="top-nav"' not in html:
        nav = make_top_nav(home_href)
        if '<div class="rightpanel">' in html:
            html = html.replace('<div class="rightpanel">', f'<div class="rightpanel">{nav}', 1)
        elif '<body>' in html:
            html = html.replace('<body>', f'<body>{nav}', 1)
        elif '<html>' in html:
            html = html.replace('<html>', f'<html>{nav}', 1)

    return html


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

# Veriden gelen İngilizce bölüm/kayıt adlarını Türkçeye çevirir
# (veri dili ne olursa olsun çıktı Türkçe kalır). Bilinmeyen adlar
# olduğu gibi korunur.
KEY_TR = {
    'Basic Information': 'Temel Bilgiler',
    'Device Information': 'Cihaz Bilgileri',
    'Device History': 'Cihaz Geçmişi',
    'Login History': 'Oturum Açma Geçmişi',
    'Privacy Policy and Terms of Service Acceptance History': 'Gizlilik Politikası ve Kullanım Şartları Kabul Geçmişi',
    'Custom Creative Tools Terms': 'Özel Yaratıcı Araçlar Şartları',
    'Family Center': 'Aile Merkezi',
    'Display Name Change': 'Görünen Ad Değişimi',
    'Email Change': 'E-posta Değişimi',
    'Mobile Number Change': 'Cep Telefonu Numarası Değişimi',
    'Password Change': 'Şifre Değişimi',
    'Snapchat Linked to Bitmoji': 'Snapchat Bitmoji ile Bağlandı',
    'Two-Factor Authentication': 'İki Adımlı Doğrulama',
    'Account deactivated / reactivated': 'Hesap Devre Dışı Bırakıldı / Yeniden Etkinleştirildi',
    'Download My Data Reports': 'Bilgilerimi İndir Raporları',
    'Analytics': 'Analiz',
    'Terms of Service Acceptance History': 'Kullanım Şartları Kabul Geçmişi',
    'Search History': 'Arama Geçmişi',
    'Support Cases': 'Destek Talepleri',
    'Selfies': 'Özçekimler',
    'Keyboard Enable Full Access History (iOS only)': 'Klavye için Tam Erişim Geçmişi (yalnızca iOS)',
    'Connected Apps': 'Bağlı Uygulamalar',
    'My Selfie': 'Selfie\u0027m',
    'Cameos Selfie': 'Cameo Selfie\u0027si',
    'Cameos Stories': 'Cameo Hikayeleri',
    'Friends': 'Arkadaşlar',
    'Friend Requests Sent': 'Gönderilen Arkadaşlık İstekleri',
    'Blocked Users': 'Engellenen Kullanıcılar',
    'Deleted Friends': 'Silinen Arkadaşlar',
    'Hidden Friend Suggestions': 'Gizlenen Arkadaş Önerileri',
    'Ignored Snapchatters': 'Yoksayılan Snapchat Kullanıcıları',
    'Pending Requests': 'Bekleyen İstekler',
    'Shortcuts': 'Kısayollar',
    'Frequent Locations': 'Sık Gidilen Konumlar',
    'Latest Location': 'En Son Gidilen Konum',
    'Home & Work': 'Ev ve İş',
    'Home, School & Work': 'Ev, Okul ve İş',
    'Daily Top Locations': 'Günlük Popüler Konumlar',
    'Top Locations Per Six-Day Period': 'Altı Günlük Dönem Başına Popüler Konumlar',
    'Location History': 'Konum Geçmişi',
    'Businesses and places you may have visited': 'Ziyaret Etmiş Olabileceğin İş Yerleri ve Yerler',
    'Actiomoji information from places you may have visited': 'Ziyaret Etmiş Olabileceğin Yerlerden Actiomoji Bilgileri',
    'Areas you may have visited in the last two years': 'Geçtiğimiz İki Yıl İçinde Ziyaret Etmiş Olabileceğin Alanlar',
    'Statistics': 'İstatistikler',
    'Spotlight': 'Sahne Işığı',
    'My AI Content': 'My AI İçeriği',
    'My AI Memory': 'My AI Hafızası',
    'Your Story Views': 'Hikaye Görüntülemelerin',
    'Friend and Public Story Views': 'Arkadaş ve Genel Hikaye Görüntülemeleri',
    'Public Users': 'Genel Kullanıcılar',
    'Publishers': 'Yayıncılar',
    'Stories': 'Hikayeler',
    'Last Active Timezone': 'Son Aktif Saat Dilimi',
    'Push Notifications': 'Anlık Bildirimler',
    'Hidden Category Sections': 'Gizli Kategori Bölümleri',
    'Outgoing Calls': 'Yaptığın Aramalar',
    'Incoming Calls': 'Gelen Aramalar',
    'Completed Calls': 'Tamamlanan Aramalar',
    'Chat Sessions': 'Sohbet Oturumları',
    'Game Sessions': 'Oyun Oturumları',
    'App Profile': 'Uygulama Profili',
    'Demographics': 'Demografik Bilgiler',
    'Subscriptions': 'Abonelikler',
    'Engagement': 'Etkileşim',
    'Discover Channels Viewed': 'İzlenen Keşfet Kanalları',
    'Breakdown of Time Spent on App': 'Uygulamada Geçirilen Zamanın Dökümü',
    'Ads You Interacted With': 'Etkileşimde Bulunduğun Reklamlar',
    'Interest Categories': 'İlgi Kategorileri',
    'Content Categories': 'İçerik Kategorileri',
    'Geographic Information': 'Coğrafi Bilgiler',
    'Interactions': 'Etkileşimler',
    'Off-Platform Sharing': 'Platform Dışı Paylaşım',
    'Mobile Ad Id': 'Mobil Reklam Kimliği',
    'Email Used to Join': 'Katılmak için Kullanılan E-posta',
    'Snap Map Places History': 'Snap Haritasındaki Yerler Geçmişi',
    # --- Tablo başlıkları (th) ve h3 bölüm başlıkları için ek çeviriler ---
    'Username': 'Kullanıcı Adı',
    'Display name': 'Görünen Ad',
    'Display Name': 'Görünen Ad',
    'Creation timestamp': 'Oluşturulma Zamanı',
    'Creation Timestamp': 'Oluşturulma Zamanı',
    'Last modified timestamp': 'Son Değiştirilme Zamanı',
    'Last Modified Timestamp': 'Son Değiştirilme Zamanı',
    'Source': 'Kaynak',
    'Country': 'Ülke',
    'Region': 'Bölge',
    'City': 'Şehir',
    'Town/city': 'İlçe/Şehir',
    'Place Name': 'Yer Adı',
    'Date': 'Tarih',
    'Time': 'Saat',
    'Timestamp': 'Zaman Damgası',
    'Date & Time': 'Tarih ve Saat',
    'Date and time': 'Tarih ve Saat',
    'Creation date': 'Oluşturulma Tarihi',
    'Creation Date': 'Oluşturulma Tarihi',
    'Created': 'Oluşturuldu',
    'Length (sec)': 'Süre (sn)',
    'Media type': 'Medya Türü',
    'Media Type': 'Medya Türü',
    'Type': 'Tür',
    'Status': 'Durum',
    'Network': 'Ağ',
    'Device': 'Cihaz',
    'Device Type': 'Cihaz Türü',
    'OS Type': 'İşletim Sistemi Türü',
    'OS Version': 'İşletim Sistemi Sürümü',
    'Make': 'Marka',
    'Model': 'Model',
    'Model ID': 'Model Kimliği',
    'Model Name': 'Model Adı',
    'Android version': 'Android Sürümü',
    'Android Version': 'Android Sürümü',
    'Email': 'E-posta',
    'Email address': 'E-posta Adresi',
    'Email Address': 'E-posta Adresi',
    'Phone Number': 'Telefon Numarası',
    'Phone number': 'Telefon Numarası',
    'Mobile Number': 'Cep Telefonu Numarası',
    'IP': 'IP',
    'Latitude': 'Enlem',
    'Longitude': 'Boylam',
    'View': 'Görüntüleme',
    'View date': 'Görüntüleme Tarihi',
    'Username:': 'Kullanıcı Adı',
    'Display name:': 'Görünen Ad',
    'Creation timestamp:': 'Oluşturulma Zamanı',
    'Last modified timestamp:': 'Son Değiştirilme Zamanı',
    'Source:': 'Kaynak',
    'Country:': 'Ülke',
    'Region:': 'Bölge',
    'City:': 'Şehir',
    'Postcode:': 'Posta Kodu',
    'People in Chat': 'Sohbetteki Kişiler',
    'Snapscore': 'Snap Puanı',
    'Share Count': 'Paylaşım Sayısı',
    'Share destination': 'Paylaşım Hedefi',
    'Shared URL': 'Paylaşılan URL',
    'App Open Count': 'Uygulama Açma Sayısı',
    'Total Friends': 'Toplam Arkadaş',
    'Advertiser name': 'Reklam Veren Adı',
    'Channel Name': 'Kanal Adı',
    'Content': 'İçerik',
    'Event': 'Olay',
    'Breakdown of Time Spent on App': 'Uygulamada Geçirilen Zamanın Dökümü',
    'Interest Categories': 'İlgi Kategorileri',
    'Content Categories': 'İçerik Kategorileri',
    'Geographic Information': 'Coğrafi Bilgiler',
    'Demographics': 'Demografik Bilgiler',
    'Interactions': 'Etkileşimler',
    'Engagement': 'Etkileşim',
    'Off-Platform Sharing': 'Platform Dışı Paylaşım',
    'Mobile Ad Id': 'Mobil Reklam Kimliği',
    'Mobile Ad ID': 'Mobil Reklam Kimliği',
    'Email Used to Join': 'Katılmak için Kullanılan E-posta',
    'Snap Map Places History': 'Snap Haritasındaki Yerler Geçmişi',
    'Account Creation Date:': 'Hesap Oluşturma Tarihi',
    'Account Creation User Agent:': 'Hesap Oluşturma Kullanıcı Ajanı',
    'Advertiser name': 'Reklam Veren Adı',
    'App Open Count:': 'Uygulama Açma Sayısı',
    'Avatar Gender:': 'Avatar Cinsiyeti',
    'Cameos body selected:': 'Cameos Gövde Seçimi',
    'Cameos selfie:': 'Cameos Selfie',
    'Channel Name': 'Kanal Adı',
    'Cohort Age:': 'Kohort Yaşı',
    'Connection Type:': 'Bağlantı Türü',
    'Content': 'İçerik',
    'Country:': 'Ülke',
    'Country Name': 'Ülke Adı',
    'Created': 'Oluşturuldu',
    'Creation Date:': 'Oluşturulma Tarihi',
    'Creation date': 'Oluşturulma Tarihi',
    'Declared Home:': 'Beyan Edilen Ev',
    'Declared Work:': 'Beyan Edilen İş',
    'Device': 'Cihaz',
    'Device Type': 'Cihaz Türü',
    'Email': 'E-posta',
    'Email:': 'E-posta',
    'Email address': 'E-posta Adresi',
    'Event': 'Olay',
    'Everyone': 'Herkes',
    'First Name:': 'Ad',
    'Hairstyle:': 'Saç Stili',
    'Inferred Home:': 'Tahmini Ev',
    'Inferred Work:': 'Tahmini İş',
    'Kabul Tarihi': 'Kabul Tarihi',
    'Kaynak': 'Kaynak',
    'Konum': 'Konum',
    'Kullanıcı Adı': 'Kullanıcı Adı',
    'Language:': 'Dil',
    'Last Active:': 'Son Aktif',
    'Last Name:': 'Soyad',
    'Latitude, Longitude': 'Enlem, Boylam',
    'Make': 'Marka',
    'Make:': 'Marka',
    'Media type': 'Medya Türü',
    'Model': 'Model',
    'Model ID:': 'Model Kimliği',
    'Model Name:': 'Model Adı',
    'Mobile Number': 'Cep Telefonu Numarası',
    'Mobile Number:': 'Cep Telefonu Numarası',
    'Nobody': 'Kimse',
    'Number of Spotlight videos watched in the past month:': 'Geçen Ay İzlenen Spotlight Videoları Sayısı',
    'OS Type:': 'İşletim Sistemi Türü',
    'OS Version:': 'İşletim Sistemi Sürümü',
    'Occurrences': 'Olay Sayısı',
    'Outfit Save Count:': 'Kıyafet Kaydetme Sayısı',
    'Paylaşım Türü': 'Paylaşım Türü',
    'Phone Number': 'Telefon Numarası',
    'Phone Number:': 'Telefon Numarası',
    'Place Name': 'Yer Adı',
    'Postcode': 'Posta Kodu',
    'Postcode:': 'Posta Kodu',
    'Registration IP:': 'Kayıt IP',
    'Result': 'Sonuç',
    'See my Cameos selfie in ads:': 'Reklamlarda Cameos Selfie\'mı Göster',
    'Share Count:': 'Paylaşım Sayısı',
    'Share destination': 'Paylaşım Hedefi',
    'Shared URL': 'Paylaşılan URL',
    'Shortcut name': 'Kısayol Adı',
    'Snapscore': 'Snap Puanı',
    'Snapscore:': 'Snap Puanı',
    'Start Time': 'Başlangıç Zamanı',
    'Status': 'Durum',
    'Story date': 'Hikaye Tarihi',
    'Story replies': 'Hikaye Yanıtları',
    'Story views': 'Hikaye Görüntülemeleri',
    'Sürüm': 'Sürüm',
    'The Number of Accounts You Follow:': 'Takip Ettiğin Hesap Sayısı',
    'Time': 'Saat',
    'Timestamp': 'Zaman Damgası',
    'Town/city': 'İlçe/Şehir',
    'TR': 'TR',
    'Tarih': 'Tarih',
    'Tarih ve saat (saatlik)': 'Tarih ve Saat (saatlik)',
    'Top content hashtags on Spotlight you interacted with:': 'Etkileşimde Bulunduğun Spotlight En Popüler Hashtagler',
    'Type': 'Tür',
    'Update date:': 'Güncelleme Tarihi',
    'Use my Cameos selfie:': 'Cameos Selfie\'mı Kullan',
    'Username': 'Kullanıcı Adı',
    'Username:': 'Kullanıcı Adı',
    'View': 'Görüntüleme',
    'View date': 'Görüntüleme Tarihi',
    'WIFI, CELL': 'WIFI, HÜCRE',
    'Yer': 'Yer',
    'Yer Konumu': 'Yer Konumu',
    'Your Total Friends:': 'Toplam Arkadaş Sayın',
    'en': 'en',
    'lat 37.189 ± 0 meters, long 40.595 ± 0 meters': 'lat 37.189 ± 0 m, long 40.595 ± 0 m',
    'lat 37.189 ± 4.18 meters, long 40.595 ± 4.18 meters': 'lat 37.189 ± 4.18 m, long 40.595 ± 4.18 m',
    'male': 'erkek',
    'not selected': 'seçilmedi',
    'ozandmrcn47': 'ozandmrcn47',
    # --- h3 bölüm başlıkları ---
    'Ads you interacted with': 'Etkileşimde Bulunduğun Reklamlar',
    'Analytics': 'Analiz',
    'App profile': 'Uygulama Profili',
    'Breakdown of time spent on app': 'Uygulamada Geçirilen Zamanın Dökümü',
    'Cameos Stories': 'Cameo Hikayeleri',
    'Cameos selfie': 'Cameos Selfie',
    'Content categories': 'İçerik Kategorileri',
    'Device history': 'Cihaz Geçmişi',
    'Device information': 'Cihaz Bilgileri',
    'Discover channels viewed': 'İzlenen Keşfet Kanalları',
    'Display name change': 'Görünen Ad Değişimi',
    'Download My Data reports': 'Bilgilerimi İndir Raporları',
    'Frequent locations': 'Sık Gidilen Konumlar',
    'Friend and Public Story views': 'Arkadaş ve Genel Hikaye Görüntülemeleri',
    'Friend requests sent': 'Gönderilen Arkadaşlık İstekleri',
    'Frequent locations': 'Sık Gidilen Konumlar',
    'Hidden friend suggestions': 'Gizlenen Arkadaş Önerileri',
    'Home & Work': 'Ev ve İş',
    'Home & work': 'Ev ve İş',
    'How can I control my information?': 'Bilgilerimi Nasıl Kontrol Edebilirim?',
    'How is my information shared?': 'Bilgilerim Nasıl Paylaşıldı?',
    'I have another privacy question.': 'Başka Bir Gizlilik Sorum Var.',
    'Incoming calls': 'Gelen Aramalar',
    'Interest categories': 'İlgi Kategorileri',
    'Last active timezone': 'Son Aktif Saat Dilimi',
    'Location history': 'Konum Geçmişi',
    'Login history': 'Oturum Açma Geçmişi',
    'Mobile ad ID': 'Mobil Reklam Kimliği',
    'My AI Hafızası': 'My AI Hafızası',
    'My AI content': 'My AI İçeriği',
    'My AI İçeriği': 'My AI İçeriği',
    'Off-platform sharing': 'Platform Dışı Paylaşım',
    'Outgoing calls': 'Yaptığın Aramalar',
    'Push notifications': 'Anlık Bildirimler',
    'Selfie\'m': 'Selfie\'m',
    'Selfie\'m': 'Selfie\'m',
    'Snap Haritası\'ndaki Yerler Geçmişi': 'Snap Haritasındaki Yerler Geçmişi',
    'Spotlight': 'Sahne Işığı',
    'Statistics': 'İstatistikler',
    'What categories and/or specific pieces of personal information has Snap collected about me?': 'Snap Hangi Kategorilerde ve/veya Belirli Kişisel Bilgileri Benim Hakkımda Topladı?',
    'What if I think some information is missing?': 'Bazı Bilgilerin Eksik Olduğunu Düşünürsem Ne Olur?',
    'What information is available in "Download My Data"?:': '"Bilgilerimi İndir"de Hangi Bilgiler Mevcut?',
    'What other information can I access?': 'Hangi Diğer Bilgilere Erişebilirim?',
    'Your Story views': 'Hikaye Görüntülemelerin',
    # --- Sol menü ve h1 başlıkları ---
    'Frequently Asked Questions': 'Sık Sorulan Sorular',
    'Login history and account information': 'Oturum Açma Geçmişi ve Hesap Bilgileri',
    'Snap history metadata': 'Snap Geçmişi Meta Verisi',
    'Chat history metadata': 'Sohbet Geçmişi Meta Verisi',
    'My AI': 'My AI',
    'User profile': 'Kullanıcı Profili',
    'Statistics & ranking': 'İstatistikler ve Sıralama',
    'Statistics & ranking': 'İstatistikler ve Sıralama',
    'Story history': 'Hikaye Geçmişi',
    'Account history': 'Hesap Geçmişi',
    'Location': 'Konum',
    'Subscriptions': 'Abonelikler',
    'In-app surveys': 'Uygulama İçi Anketler',
    'Talk history': 'Konuşma Geçmişi',
    'My Selfie & Cameos': 'Selfie\'m ve Cameolar',
    'My Selfie & Cameos': 'Selfie\'m ve Cameolar',
    'Communities': 'Topluluklar',
    # --- h1 başlıkları ---
    'Chat history metadata': 'Sohbet Geçmişi Meta Verisi',
    'Snap history metadata': 'Snap Geçmişi Meta Verisi',
    'Login history and account information': 'Oturum Açma Geçmişi ve Hesap Bilgileri',
    'Account history': 'Hesap Geçmişi',
    'Bitmoji': 'Bitmoji',
    'My Selfie & Cameos': 'Selfie\'m ve Cameolar',
    'My Selfie & Cameos': 'Selfie\'m ve Cameolar',
    'Frequently Asked Questions': 'Sık Sorulan Sorular',
    'Communities': 'Topluluklar',
    'In-app surveys': 'Uygulama İçi Anketler',
    'Location': 'Konum',
    'Statistics & ranking': 'İstatistikler ve Sıralama',
    'Statistics & ranking': 'İstatistikler ve Sıralama',
    'Story history': 'Hikaye Geçmişi',
    'Subscriptions': 'Abonelikler',
    'Talk history': 'Konuşma Geçmişi',
    'User profile': 'Kullanıcı Profili',
    # --- Giriş paragrafları (chat_history.html, snap_history.html) ---
    'This section includes information about Chats you have sent and received, organised by conversation.': 'Bu bölüm, gönderdiğiniz ve aldığınız Sohbetleri konuşma bazında düzenleyerek bilgiler içerir.',
    'If you saved a Chat in a group or individual chat conversation, you will see a "Saved" icon and the contents of the chat when you click into a particular conversation history.': 'Bir grup veya bireysel sohbet konuşmasında bir Sohbeti kaydettiyseniz, belirli bir konuşma geçmişine tıkladığınızda "Kaydedildi" simgesini ve sohbetin içeriğini görürsünüz.',
    'If the chat was not saved, you will see metadata information, including the person or group you were chatting with and the timestamps of messages sent and received.': 'Sohbet kaydedilmemişse, sohbet ettiğiniz kişi veya grup ile gönderilen/alınan mesajların zaman damgaları dahil meta veri bilgilerini görürsünüz.',
    'Group chats will be listed by the name you have given to the group chat, or if there is no name, they will be named with the first three participants in the group chat.': 'Grup sohbetleri, grup sohbete verdiğiniz ada göre listelenir; isim yoksa grup sohbetteki ilk üç katılımcıyla adlandırılır.',
    'This section includes metadata information about Snaps you have recently sent and received, including the timestamp when it was sent or received and the type of media shared (video, image, media, etc.), which is represented by an icon.': 'Bu bölüm, son gönderdiğiniz ve aldığınız Snap\'lerin meta veri bilgilerini içerir; gönderilme/alma zaman damgası ve paylaşılan medya türü (video, resim, medya vb.) bir simgeyle gösterilir.',
    'If you have saved a Snap in Chat, it will be available in the Chat media folder of your data download, if you elected to include your Memories and other saved med': 'Sohbet\'te bir Snap kaydettiyseniz, Anılar ve diğer kaydedilmiş medyaları dahil etmeyi seçtiyseniz, veri indirmenizin Sohbet medya klasöründe mevcut olacaktır.',
}

def tr(label):
    """Bölüm/kayıt adını Türkçeye çevirir (bilinmeyenler aynen kalır).
    Case-insensitive arama yapar; bilinen son ekleri (:** ` : ;) temizler."""
    if not label:
        return label
    key = label.strip()
    for suf in ('**', '`', ':', ';'):
        if key.endswith(suf):
            key = key[:-len(suf)].strip()
    # Önce birebir, sonra case-insensitive ara
    if key in KEY_TR:
        return KEY_TR[key]
    low = key.lower()
    for k, v in KEY_TR.items():
        if k.lower() == low:
            return v
    return label

# ---------------------------------------------------------------------------
# Modern UI — Paylaşılan CSS ve Modal JS
# ---------------------------------------------------------------------------

MODERN_CSS = """<style>
/* --- Modern UI Ekleri --- */
body{width:100%!important;max-width:1300px!important;margin:24px auto!important;padding:0 24px!important;box-sizing:border-box!important}
.leftpanel{display:none!important}
.rightpanel{padding-left:0!important;padding-top:0!important;width:100%!important;box-sizing:border-box!important}
.top-nav{display:flex!important;align-items:center!important;justify-content:flex-start!important;gap:16px!important;margin-bottom:24px!important;padding-bottom:14px!important;border-bottom:1px solid #e5e5e5!important}
.home-ghost-btn{display:inline-flex!important;align-items:center!important;gap:10px!important;text-decoration:none!important;color:#111!important;font-weight:700!important;font-size:14px!important;padding:8px 18px!important;border-radius:50px!important;background:#FFFC00!important;box-shadow:0 3px 10px rgba(0,0,0,.12)!important;transition:transform .15s,box-shadow .15s!important}
.home-ghost-btn:hover{transform:translateY(-2px)!important;box-shadow:0 6px 18px rgba(0,0,0,.22)!important}
.ghost-nav{width:28px!important;height:28px!important;display:block!important;object-fit:contain!important}
.home-ghost-text{font-family:'Avenir Next','Helvetica Neue',Arial,sans-serif!important;font-weight:700!important;letter-spacing:.2px!important}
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
/* ===== Dark/Light Theme ===== */
html{transition:background .3s ease,color .3s ease}
body{transition:background .3s ease,color .3s ease}
.theme-btn{position:fixed;top:16px;right:16px;z-index:9999;width:44px;height:44px;border-radius:50%;border:2px solid rgba(0,0,0,.12);background:#fff;color:#333;font-size:20px;cursor:pointer;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 10px rgba(0,0,0,.12);transition:all .25s ease;backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
.theme-btn:hover{transform:scale(1.1);box-shadow:0 4px 16px rgba(0,0,0,.2)}
.theme-btn:active{transform:scale(.95)}
[data-theme="dark"] .theme-btn{background:#1e2028;border-color:rgba(255,255,255,.15);color:#FFFC00;box-shadow:0 2px 10px rgba(0,0,0,.4)}
/* Dark: body & layout */
[data-theme="dark"] body{background:#0f1117!important;color:#d4d4d8!important}
[data-theme="dark"] .rightpanel{background:transparent!important}
[data-theme="dark"] .leftpanel{background:#161822!important}
[data-theme="dark"] .leftpanel a{color:#aaa!important}
[data-theme="dark"] .leftpanel a:hover{color:#fff!important;background:rgba(255,255,255,.06)!important}
[data-theme="dark"] .top-nav{border-bottom-color:#222!important}
[data-theme="dark"] .home-ghost-btn{color:#fff!important}
/* Dark: kartlar */
[data-theme="dark"] .media-card{background:#1a1d25!important;border-color:#2a2d35!important}
[data-theme="dark"] .media-card .meta{color:#999!important}
[data-theme="dark"] .media-card .meta .date{color:#ccc!important}
[data-theme="dark"] .media-card .meta .loc{color:#888!important}
[data-theme="dark"] .msg-card{background:#1a1d25!important;border-color:#2a2d35!important}
[data-theme="dark"] .msg-card .msg-header h4{color:#eee!important}
[data-theme="dark"] .msg-card .msg-content{color:#bbb!important}
[data-theme="dark"] .msg-card .msg-date{color:#666!important}
[data-theme="dark"] .tablo-card{background:#1a1d25!important;border-left-color:#4da6ff!important}
[data-theme="dark"] .tablo-card .tc-header{color:#eee!important}
[data-theme="dark"] .tablo-card .tc-body{color:#bbb!important}
[data-theme="dark"] .tablo-card .tc-date{color:#666!important}
/* Dark: thread listesi */
[data-theme="dark"] .thread-list{background:#1a1d25!important;border-color:#2a2d35!important}
[data-theme="dark"] .thread-list:hover{background:#1e2130!important}
[data-theme="dark"] .single_chat{color:#d4d4d8!important}
[data-theme="dark"] .single_chat:hover{background:rgba(255,255,255,.06)!important}
/* Dark: sayfalama */
[data-theme="dark"] .sm-pager span{color:#888!important}
[data-theme="dark"] .sm-pager .page-btn{background:#1a1d25!important;color:#bbb!important;border-color:#333!important}
[data-theme="dark"] .sm-pager .page-btn:hover{background:#FFFC00!important;color:#111!important}
[data-theme="dark"] .sm-pager .page-btn.active{background:#FFFC00!important;color:#111!important;box-shadow:0 0 0 2px #FFFC00!important}
[data-theme="dark"] .sm-pager button{background:#1a1d25!important;color:#bbb!important}
/* Dark: tablolar */
[data-theme="dark"] .rightpanel table{background:#1a1d25!important}
[data-theme="dark"] .rightpanel thead{background:#1e2130!important}
[data-theme="dark"] .rightpanel table th{background:#1e2130!important;color:#ccc!important;border-bottom-color:#333!important}
[data-theme="dark"] .rightpanel table td{color:#bbb!important;border-bottom-color:#222!important}
[data-theme="dark"] .rightpanel table tr:hover td{background:rgba(255,255,255,.04)!important}
/* Dark: modal */
[data-theme="dark"] .modal-overlay{background:rgba(0,0,0,.92)!important}
[data-theme="dark"] .modal-caption{color:#999!important}
/* Dark: galeri grid */
[data-theme="dark"] .gallery-grid{gap:14px}
/* Dark: hero & index */
[data-theme="dark"] .hero{background:#161822!important}
[data-theme="dark"] .chip{background:#1a1d25!important;border-color:#2a2d35!important;color:#ccc!important}
[data-theme="dark"] .chip-label{color:#888!important}
[data-theme="dark"] .chip-val{color:#fff!important}
[data-theme="dark"] .tile{background:#1a1d25!important;border-color:#2a2d35!important}
[data-theme="dark"] .tile:hover{background:#1e2130!important}
[data-theme="dark"] .tile p{color:#999!important}
[data-theme="dark"] .empty{color:#666!important}
[data-theme="dark"] .footer{color:#555!important}
/* Dark: FAB & badge */
[data-theme="dark"] .media-fab{box-shadow:0 4px 16px rgba(0,0,0,.5)!important}
[data-theme="dark"] .src-account-badge{background:rgba(77,166,255,.15)!important;color:#4da6ff!important;border-color:rgba(77,166,255,.3)!important}
[data-theme="dark"] .badge{color:#eee!important}
/* Dark: scrollbar */
[data-theme="dark"] ::-webkit-scrollbar{width:8px;height:8px}
[data-theme="dark"] ::-webkit-scrollbar-track{background:#161822}
[data-theme="dark"] ::-webkit-scrollbar-thumb{background:#333;border-radius:4px}
[data-theme="dark"] ::-webkit-scrollbar-thumb:hover{background:#444}
/* Dark: strip/modal alt gezinme */
[data-theme="dark"] .strip-item{background:#111!important}
[data-theme="dark"] .strip-nav{background:rgba(255,255,255,.1)!important;color:#fff!important}
[data-theme="dark"] .modal-strip{background:rgba(255,255,255,.05)!important}
.media-card .play-icon svg{fill:#fff;width:22px;height:22px;margin-left:3px}
.media-card .meta{padding:8px 10px;font-size:12px;color:#555}
.media-card .meta .date{font-weight:600;color:#333}
.media-card .meta .loc{color:#888;font-size:11px;margin-top:2px}
.gallery-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));
gap:16px;padding:12px 0}
/* Saklanan Medya sayfalayıcı çubuğu */
.sm-pager{display:flex;align-items:center;gap:14px;margin:4px 0 6px;flex-wrap:wrap}
.sm-pager span{font-size:13px;color:#666;font-weight:600}
.sm-pager button{border:none;cursor:pointer;background:#FFFC00;color:#111;font-weight:700;
font-size:13px;padding:10px 18px;border-radius:50px;box-shadow:0 4px 14px rgba(0,0,0,.18);
transition:transform .15s,box-shadow .15s}
.sm-pager button:hover{transform:translateY(-1px);box-shadow:0 7px 18px rgba(0,0,0,.28)}
.sm-pager button:disabled{opacity:.45;cursor:default;transform:none}
.sm-pager .sm-progress{height:8px;flex:1;min-width:120px;max-width:320px;border-radius:4px;
background:#e8e8e8;overflow:hidden}
.sm-pager .sm-progress i{display:block;height:100%;width:0%;background:#0099FF;border-radius:4px;
transition:width .2s}
/* Sayfa numaralı pagination butonları */
.sm-pager .page-btns{display:flex;gap:6px;flex-wrap:wrap;justify-content:center}
.sm-pager .page-btn{border:none;cursor:pointer;background:#fff;color:#333;font-weight:600;
font-size:13px;width:36px;height:36px;border-radius:50%;display:flex;align-items:center;justify-content:center;
box-shadow:0 2px 6px rgba(0,0,0,.12);transition:all .15s}
.sm-pager .page-btn:hover{background:#FFFC00;color:#111;transform:translateY(-2px);box-shadow:0 4px 12px rgba(255,252,0,.4)}
.sm-pager .page-btn.active{background:#FFFC00;color:#111;box-shadow:0 0 0 2px #111, 0 4px 12px rgba(255,252,0,.4);font-weight:800}
.sm-pager .page-btn:focus{outline:none;box-shadow:0 0 0 3px rgba(0,153,255,.5)}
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
/* Modal alt gezinme şeridi */
.strip-wrap{display:flex;align-items:center;gap:8px;max-width:92vw;margin-top:10px}
.modal-strip{display:flex;gap:8px;flex:1;min-width:0;padding:8px 12px;
overflow-x:auto;background:rgba(255,255,255,.07);border-radius:10px;
scrollbar-width:thin;align-items:center}
.modal-strip::-webkit-scrollbar{height:8px}
.modal-strip::-webkit-scrollbar-thumb{background:rgba(255,255,255,.35);border-radius:4px}
.modal-strip::-webkit-scrollbar-thumb:hover{background:rgba(255,255,255,.55)}
.modal-strip::-webkit-scrollbar-track{background:rgba(255,255,255,.08);border-radius:4px}
.strip-nav{flex:none;width:38px;height:38px;border-radius:50%;border:none;cursor:pointer;
background:rgba(255,255,255,.14);color:#fff;font-size:22px;line-height:1;
display:flex;align-items:center;justify-content:center;padding:0;
transition:background .15s,opacity .15s;user-select:none}
.strip-nav:hover{background:rgba(255,255,255,.3)}
.strip-nav:disabled{opacity:.25;cursor:default}
.strip-item{width:56px;height:56px;flex:none;border-radius:8px;overflow:hidden;
cursor:pointer;border:2px solid transparent;opacity:.75;transition:opacity .15s;
background:#111;position:relative}
.strip-item:hover{opacity:1}
.strip-item.active{border-color:#FFFC00;opacity:1}
.strip-item img{width:100%;height:100%;object-fit:cover;display:block}
.strip-item .strip-play{position:absolute;inset:0;display:flex;align-items:center;
justify-content:center;color:#FFFC00;font-size:18px;font-weight:700;
text-shadow:0 0 6px rgba(0,0,0,.9)}
/* Sohbet listesi butonları — kart görünümü */
.thread-list{border-bottom:0.5px solid #eee;border-radius:10px;overflow:hidden;
margin:2px 0;background:#fff}
.thread-list:hover{background:#fafafa}
.single_chat{background:transparent;font-size:14px;font-weight:500;color:#222;
letter-spacing:.1px;transition:background .15s}
.single_chat:hover{background:#f6f6f6!important}
/* Alt sayfalarda 'Medya' düğmesi (FAB) */
.media-fab{position:fixed;right:22px;bottom:22px;z-index:5000;border:none;cursor:pointer;
background:#FFFC00;color:#111;font-weight:700;font-size:14px;padding:13px 20px;
border-radius:50px;box-shadow:0 6px 20px rgba(0,0,0,.35);display:flex;
align-items:center;gap:8px;transition:transform .15s,box-shadow .15s}
.media-fab:hover{transform:translateY(-2px);box-shadow:0 10px 26px rgba(0,0,0,.45)}
.media-fab .fab-dot{width:10px;height:10px;border-radius:50%;background:#111;display:inline-block}
</style>"""

MODAL_JS = """<script>
(function(){
var overlay=document.getElementById('media-modal');
if(!overlay)return;
var STRIP_MAX=64;
var content=overlay.querySelector('.modal-content');
var caption=overlay.querySelector('.modal-caption');
var strip=overlay.querySelector('.modal-strip');
var stripPrev=document.querySelector('.strip-nav.prev');
var stripNext=document.querySelector('.strip-nav.next');
var items=[];
var idx=0;
var thumbCache={};
function refreshItems(){
  items=Array.from(document.querySelectorAll('[data-modal-src]'));
}
function updStripNav(){
  if(!strip)return;
  if(stripPrev)stripPrev.disabled=strip.scrollLeft<=2;
  if(stripNext)stripNext.disabled=strip.scrollLeft+strip.clientWidth>=strip.scrollWidth-2;
}
function makeVideoThumb(src,imgEl,pbEl){
  if(thumbCache[src]){
    imgEl.src=thumbCache[src];imgEl.style.display='block';
    if(pbEl)pbEl.style.display='none';
    return;
  }
  var v=document.createElement('video');
  v.muted=true;v.preload='metadata';v.playsInline=true;
  v.style.display='none';
  document.body.appendChild(v);
  function draw(){
    try{
      var c=document.createElement('canvas');
      c.width=112;c.height=112;
      c.getContext('2d').drawImage(v,0,0,c.width,c.height);
      var data=c.toDataURL('image/jpeg',0.55);
      thumbCache[src]=data;
      imgEl.src=data;imgEl.style.display='block';
      if(pbEl)pbEl.style.display='none';
    }catch(e){}
    try{v.remove();}catch(e){}
  }
  v.addEventListener('loadeddata',function(){
    try{v.currentTime=Math.min(0.1,(v.duration||2)/2);}catch(e){}
    v.addEventListener('seeked',draw,{once:true});
    try{v.play().then(function(){v.pause();}).catch(function(){});}catch(e){}
  },{once:true});
  v.addEventListener('error',function(){try{v.remove();}catch(e){}},{once:true});
  v.src=src;
  v.load();
}
function renderStrip(){
  if(!strip)return;
  strip.innerHTML='';
  // Performans için tüm öğeler değil, yalnızca aktif civarı bir pencere
  var half=Math.floor(STRIP_MAX/2);
  var from=Math.max(0,idx-half);
  var to=Math.min(items.length,from+STRIP_MAX);
  for(var j=from;j<to;j++){
    (function(j){
      var t=document.createElement('div');
      var el=items[j];
      var isVid=(el.getAttribute('data-modal-type')||'image')==='video';
      t.className='strip-item'+(j===idx?' active':'');
      var im=document.createElement('img');
      im.src=el.getAttribute('data-modal-src');
      im.loading='lazy';im.alt='';
      t.appendChild(im);
      if(isVid){
        im.style.display='none';
        var pb=document.createElement('span');
        pb.className='strip-play';pb.textContent='\\u25B6';
        t.appendChild(pb);
        makeVideoThumb(el.getAttribute('data-modal-src'),im,pb);
      }
      t.addEventListener('click',function(){show(j);});
      strip.appendChild(t);
    })(j);
  }
  var act=strip.querySelector('.active');
  if(act&&act.scrollIntoView){act.scrollIntoView({inline:'center',block:'nearest'});}
  updStripNav();
}
function show(i){
  refreshItems();
  if(!items.length)return;
  if(i<0)i=items.length-1;
  if(i>=items.length)i=0;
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
  renderStrip();
}
// Sonradan sayfalanarak eklenen kartlar da dahil HER kart için tek sefer
// bağlanan delegasyon (performanslı).
document.addEventListener('click',function(e){
  var el=e.target&&e.target.closest?e.target.closest('[data-modal-src]'):null;
  if(!el)return;
  var all=document.querySelectorAll('[data-modal-src]');
  for(var i=0;i<all.length;i++){
    if(all[i]===el){show(i);return;}
  }
});
function closeModal(){
  overlay.classList.remove('active');
  content.innerHTML='';
  if(strip)strip.innerHTML='';
}
document.querySelector('.modal-close').addEventListener('click',closeModal);
document.querySelector('.modal-nav.prev').addEventListener('click',function(){show(idx-1);});
document.querySelector('.modal-nav.next').addEventListener('click',function(){show(idx+1);});
if(stripPrev)stripPrev.addEventListener('click',function(){
  if(strip)strip.scrollBy({left:-320,behavior:'smooth'});
});
if(stripNext)stripNext.addEventListener('click',function(){
  if(strip)strip.scrollBy({left:320,behavior:'smooth'});
});
if(strip)strip.addEventListener('scroll',updStripNav,{passive:true});
window.openMediaModal=function(){ refreshItems(); if(items.length)show(0); };
document.addEventListener('keydown',function(e){
  if(!overlay.classList.contains('active'))return;
  if(e.key==='Escape'){closeModal();}
  if(e.key==='ArrowLeft')show(idx-1);
  if(e.key==='ArrowRight')show(idx+1);
});
overlay.addEventListener('click',function(e){
  if(e.target===overlay){closeModal();}
});
refreshItems();
})();
</script>"""

MODAL_HTML = ('<div id="media-modal" class="modal-overlay">'
              '<button class="modal-close">&times;</button>'
              '<button class="modal-nav prev">&#8249;</button>'
              '<button class="modal-nav next">&#8250;</button>'
              '<div class="modal-content"></div>'
              '<div class="modal-caption"></div>'
              '<div class="strip-wrap">'
              '<button class="strip-nav prev" title="Sola kaydır">&#8249;</button>'
              '<div class="modal-strip"></div>'
              '<button class="strip-nav next" title="Sağa kaydır">&#8250;</button>'
              '</div></div>')

THEME_JS = r"""<script>
(function(){
var b=document.body;
var d=document.documentElement;
function applyTheme(t){
  b.setAttribute('data-theme',t);
  d.setAttribute('data-theme',t);
  var btn=document.querySelector('.theme-btn');
  if(btn) btn.innerHTML=t==='dark'?'&#9728;':'&#9790;';
}
var saved=localStorage.getItem('theme');
if(saved){applyTheme(saved);}
else if(window.matchMedia&&window.matchMedia('(prefers-color-scheme:dark)').matches){applyTheme('dark');localStorage.setItem('theme','dark');}
else{applyTheme('light');localStorage.setItem('theme','light');}
window.toggleTheme=function(){
  var cur=b.getAttribute('data-theme')||'light';
  var next=cur==='dark'?'light':'dark';
  applyTheme(next);
  localStorage.setItem('theme',next);
};
})();
</script>"""

THEME_BTN = '<button class="theme-btn" onclick="toggleTheme()" title="Tema degistir"></button>'

PAGER_JS = r"""<script>
(function(){
var grid = document.getElementById('sm-grid');
var page1Html = grid ? grid.innerHTML : '';
var rest;
try{ rest = JSON.parse((document.getElementById('sm-rest')||{}).textContent||'[]'); }
catch(e){ rest = []; }
var totalPages = rest.length + 1;
var currentPage = 1;

// Sayfa numarası butonlarını güncelle
function updatePager(activePage){
  document.querySelectorAll('.page-btn').forEach(function(btn){
    var page = parseInt(btn.getAttribute('data-page'), 10);
    if(page === activePage){
      btn.classList.add('active');
      btn.setAttribute('aria-current', 'page');
    }else{
      btn.classList.remove('active');
      btn.removeAttribute('aria-current');
    }
  });
  // Top/bottom pager span'larını güncelle
  document.querySelectorAll('.sm-pager span').forEach(function(sp){
    var match = sp.textContent.match(/\([^)]+\)/);
    var countSuffix = match ? ' ' + match[0] : '';
    sp.textContent = 'Sayfa ' + activePage + ' / ' + totalPages + countSuffix;
  });
}

// Sayfa yükle
function loadPage(page){
  if(page < 1 || page > totalPages) return;
  var grid = document.getElementById('sm-grid');
  if(!grid) return;
  if(page === 1){
    grid.innerHTML = page1Html;
  } else {
    var idx = page - 2; // rest dizisinde 0-indexli
    if(idx < 0 || idx >= rest.length) return;
    grid.innerHTML = rest[idx].join('');
  }
  currentPage = page;
  updatePager(page);
  // Sayfa en üste scroll et (hafif)
  window.scrollTo({top: 0, behavior: 'smooth'});
}

// Sayfa butonlarına tıklama delegasyonu
document.addEventListener('click', function(e){
  var btn = e.target.closest('.page-btn');
  if(btn){
    var page = parseInt(btn.getAttribute('data-page'), 10);
    if(page) loadPage(page);
  }
});

// Klavye navigasyonu (sol/sag ok)
document.addEventListener('keydown', function(e){
  var modal = document.getElementById('media-modal');
  if(modal && modal.classList.contains('active')) return;
  if(e.key === 'ArrowLeft') loadPage(currentPage - 1);
  else if(e.key === 'ArrowRight') loadPage(currentPage + 1);
});

// Ilk yuklemede pager'i ayarla
updatePager(1);
})();
</script>"""

# .src-account-badge: hangi hesaptan geldigini gosteren kucuk badge (sadece iki hesap birlestirince gorunur)
_ACCOUNT_BADGE_CSS = ('<style>.src-account-badge{display:inline-block;background:rgba(0,153,255,.18);'
                      'color:#29b6f6;border:1px solid rgba(41,182,246,.35);border-radius:20px;'
                      'font-size:10px;font-weight:700;padding:1px 7px;margin-top:3px;'
                      'letter-spacing:.3px;max-width:100%;overflow:hidden;text-overflow:ellipsis;'
                      'white-space:nowrap}</style>')
MODERN_CSS = MODERN_CSS.replace('</style>', _ACCOUNT_BADGE_CSS + '</style>', 1)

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
# build_tablo ile yeniden üretilen ek sayfalar (h3 + tablo yapısına uygun)
REGEN_MISC = ['account.html', 'user_profile.html', 'ranking.html',
              'location_history.html', 'subscriptions.html',
              'cameos_metadata.html', 'bitmoji.html',
              'snap_map_places_history.html', 'in_app_reports.html',
              'talk_history.html']
# Tablosuz/h3'süz sayfalar: en yeni kaynaktan kopyalanır + MODERN_CSS eklenir
REGEN_INJECT = ['faq.html', 'in_app_surveys.html',
                'feature_emails.html', 'search_history.html']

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


def _tag_records_with_source(data, src_account):
    """Bir JSON verisindeki liste kaydı için her dict'e '_src_account' alanı ekler.
    Zaten etiketli kayıtlara dokunmaz. Hangi hesaptan geldiğini izlemek için."""
    if not src_account:
        return data
    if isinstance(data, dict):
        out = {}
        for k, v in data.items():
            if isinstance(v, list):
                out[k] = [
                    dict(item, _src_account=src_account)
                    if isinstance(item, dict) and '_src_account' not in item
                    else item
                    for item in v
                ]
            elif isinstance(v, dict):
                out[k] = _tag_records_with_source(v, src_account)
            else:
                out[k] = v
        return out
    if isinstance(data, list):
        return [
            dict(item, _src_account=src_account)
            if isinstance(item, dict) and '_src_account' not in item
            else item
            for item in data
        ]
    return data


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
    """synceddata içindeki TÜM klasörleri yedekler (backups/ kendi kendini yedeklememesi için hariç).
    json/, html/ yanı sıra chat_media/, memories/ ve ileride eklenebilecek yeni klasörler de dahil edilir."""
    bak_root = os.path.join(synced_data, BACKUPS)
    dest = os.path.join(bak_root, run_ts)
    made = []
    # synceddata içindeki TÜM alt klasörleri tara (backups/ hariç)
    try:
        all_subdirs = [
            d for d in os.listdir(synced_data)
            if os.path.isdir(os.path.join(synced_data, d)) and d != BACKUPS
        ]
    except Exception:
        all_subdirs = []
    # Önce bilinen kritik klasörler, sonra diğerleri (sıra tutarlılık için)
    priority = [JSON_DIR, HTML_DIR]
    ordered = [d for d in priority if d in all_subdirs] + \
              [d for d in sorted(all_subdirs) if d not in priority]
    for sub in ordered:
        src = os.path.join(synced_data, sub)
        # Resim/video medya dosyaları yedeklenmez (büyük boyut / gereksiz)
        if sub in (CHAT_MEDIA_DIR, MEMORIES_DIR):
            continue
        if os.path.isdir(src):
            copy_tree(src, os.path.join(dest, sub))
            made.append(sub)
    if made:
        # Kullanıcı bilgileri yedek içinde ayrıca saklanır
        write_json_file(os.path.join(dest, 'meta.json'), meta)
        # Backup içindeki HTML'lerdeki Ana Menü linkini düzelt (../index.html -> ../../index.html)
        bak_html_dir = os.path.join(dest, HTML_DIR)
        if os.path.isdir(bak_html_dir):
            for fname in os.listdir(bak_html_dir):
                if fname.endswith('.html'):
                    fpath = os.path.join(bak_html_dir, fname)
                    try:
                        with open(fpath, encoding='utf-8') as _f:
                            _content = _f.read()
                        _fixed = _content.replace('href="../index.html"', 'href="../../index.html"')
                        if _fixed != _content:
                            with open(fpath, 'w', encoding='utf-8') as _f:
                                _f.write(_fixed)
                    except Exception:
                        pass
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
    # Tek hesap zorla: sadece ilk kullanıcı adı alınır, başkaları atılır
    meta = {'usernames': dict(usernames) if isinstance(usernames, dict) else {}, 'conflict': False, 'chosen': (next((v for v in (usernames.values() if isinstance(usernames, dict) else usernames) if v), None) if usernames else None)}
    # Tek hesap zorla: dict yerine düzgün yapı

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
        meta['conflict'] = False
        return base, named[0][2], meta

    # İki farklı hesap birleştirme yasak — durdur
    print('\n!!! HATA: İki farklı kullanıcı adı tespit edildi.')
    print('!!! Mevcut kullanıcı bilgileri:')
    for i, label, root_dir, u in named:
        print(f'   [{i + 1}] {u}   ({label})')
    print('!!! Tek kullanıcı ile deneyiniz (iki farklı hesap birleştirilmeyecektir).')
    meta['conflict'] = True
    meta['chosen'] = None
    meta['usernames'] = dict(usernames) if isinstance(usernames, dict) else {}
    raise SystemExit('İki farklı kullanıcı adı — tek hesap zorla')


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

def build_media_owner_index(chat_dict, snap_dict):
    """chat/snap mesajlarındaki 'Media IDs' -> (kaynak, konuşma, tarih, gönderen,
    Ben mi, src_account) eşlemesi kurar. Saklanan medya galerisinde her dosyanın
    sahibini, yönünü (Giden/Gelen) ve kaynak hesabını göstermek için."""
    index = {}
    for src_name, d in (('Sohbet', chat_dict), ('Snap', snap_dict)):
        if not isinstance(d, dict):
            continue
        for conv, msgs in d.items():
            if not isinstance(msgs, list):
                continue
            for m in msgs:
                mid = ''
                if isinstance(m, dict):
                    mid = m.get('Media IDs') or ''
                if not mid:
                    continue
                src_account = m.get('_src_account', '') if isinstance(m, dict) else ''
                index.setdefault(mid, (src_name, conv,
                                       m.get('Created') or '' if isinstance(m, dict) else '',
                                       m.get('From') or '' if isinstance(m, dict) else '',
                                       bool(m.get('IsSender')) if isinstance(m, dict) else False,
                                       src_account))
    return index


def _saved_media_cards(media_dir, owner_index, rel_base):
    """chat_media/ dosyalarını (yeni -> eski) thumbnail kart listesine çevirir.
    Sahibi biliniyorsa yön (Giden/Gelen), konuşma ve tarih yazılır; bilinmiyorsa
    yalnızca tarih gösterilir. Kart dizisi (list[str]) döndürür."""
    if not media_dir or not os.path.isdir(media_dir):
        return []
    try:
        files = sorted(os.listdir(media_dir), reverse=True)
    except OSError:
        return []
    base = rel_base or ''
    if base and not base.endswith('/'):
        base += '/'
    cards = []
    for f in files:
        if os.path.splitext(f)[1].lower() not in ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.mp4', '.mov', '.webm'):
            continue
        mid = f.split('_', 1)[1] if '_' in f else os.path.splitext(f)[0]
        mid = os.path.splitext(mid)[0]
        src = base + f
        is_vid = os.path.splitext(f)[1].lower() in ('.mp4', '.mov', '.webm')
        owner = owner_index.get(mid) if owner_index else None
        dt = f.split('_')[0] if '_' in f else ''
        src_badge = ''
        if owner:
            src_name, conv, created, from_, is_sender = owner[:5]
            src_account = owner[5] if len(owner) > 5 else ''
            if is_sender:
                cap = f'Ben → {conv}'
            else:
                cap = f'{from_ or conv} → Bana'
            cap += f' · {created or dt}'
            src_badge = src_name
        else:
            src_account = ''
            cap = dt or f
        if is_vid:
            media_content = (f'<div style="position:relative;">'
                             f'<video class="thumb-vid" src="{esc(src)}#t=0.1" preload="metadata" muted playsinline></video>'
                             f'<div class="play-icon"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg></div>'
                             f'</div>')
            dtype = 'video'
        else:
            media_content = f'<img class="thumb" src="{esc(src)}" loading="lazy" alt="medya">'
            dtype = 'image'
        meta = '<div class="meta"><div class="date">' + esc(cap) + '</div>'
        if src_badge:
            meta += '<div class="loc">' + esc(src_badge) + '</div>'
        if src_account:
            meta += '<div class="src-account-badge">@' + esc(src_account) + '</div>'
        meta += '</div>'
        cap_display = cap
        cards.append(
            f'<div class="media-card" data-modal-src="{esc(src)}" '
            f'data-modal-type="{dtype}" data-modal-caption="{esc(cap_display)}">'
            + media_content + meta + '</div>')
    return cards


def build_thread_main(html_dirs, rel, keys, sub_dir, label):
    """chat_history.html / snap_history.html ana sayfalarını üretir.
    (Saklanan Medya galerisi bu sayfalarda DEĞİL, ayrı saved_media.html
    sayfasında bulunur — böylece ana sayfalar hızlı yüklenir.)"""
    refp = find_ref(html_dirs, rel)
    if not refp:
        print(f'   UYARI: {rel} referansı bulunamadı!')
        return None
    ref = _strip_modern_css(norm(read_text(refp)))
    bidx = ref.find('<div style="border: ridge')
    if bidx == -1:
        bidx = ref.find('<div class="rightpanel">')
    prefix = ref[:bidx] if bidx != -1 else ''
    bdx = ref.find('</body>')
    suffix = ref[bdx:] if bdx != -1 else ''
    buttons = ''.join(thread_button(key, sub_dir, label) for key in sorted(keys))
    content = (prefix + MODERN_CSS + BORDER_OPEN + buttons + BORDER_CLOSE
               + RIGHTPANEL_CLOSE + THEME_BTN + THEME_JS + suffix)
    return translate_chrome(clean_html_page(content, '../index.html'))


def build_inject_page(html_dirs, rel):
    """En yeni kaynaktan sayfayı kopyalar; stil bloğunu MODERN_CSS ile
    değiştirirse sayfa görünümü modernize edilir. Tablosuz/h3'süz statik
    sayfalar (faq, in_app_surveys, feature_emails, search_history) için."""
    refp = find_ref(html_dirs, rel)
    if not refp:
        print(f'   UYARI: {rel} referansı bulunamadı!')
        return None
    ref = _strip_modern_css(norm(read_text(refp)))
    if '<link rel="stylesheet"' in ref or 'preview__inner' in ref:
        # Harici stilli (Canva-export) sayfa: stil eklentisi yapma, aynen koru
        return ref
    # Sayfanın ORİJİNAL stilini KORU, MODERN_CSS'i ayrı bir <style> bloğu olarak
    # hemen ardına EKLE. (Önceki davranış orijinal stili tamamen değiştiriyordu;
    # bu yüzden faq/in_app_surveys gibi sayfalar base düzenini kaybediyordu.)
    st = ref.find('<style')
    se = -1
    if st != -1:
        se = ref.find('</style>', st)
    if st != -1 and se != -1:
        end_pos = se + len('</style>')
        ref = ref[:end_pos] + MODERN_CSS + ref[end_pos:]
    elif '<head>' in ref:
        ref = ref.replace('<head>', '<head>' + MODERN_CSS, 1)
    else:
        ref = MODERN_CSS + ref
    bdx = ref.rfind('</body>')
    if bdx != -1:
        ref = ref[:bdx] + THEME_BTN + THEME_JS + ref[bdx:]
    return translate_chrome(clean_html_page(ref, '../index.html'))


def _username_summary_section(user_meta):
    """Birleştirilmiş hesaplarda toplanan kullanıcı adlarını gösteren bölüm."""
    if not user_meta:
        return ''
    labels = user_meta.get('usernames') or {}
    if isinstance(labels, list):
        labels = {str(i): v for i, v in enumerate(labels)}
    chosen = user_meta.get('chosen') or ''
    conflict = user_meta.get('conflict') or False
    if not labels and not chosen:
        return ''
    rows = []
    for label, uname in sorted(labels.items()):
        rows.append(
            f'<tr><td>{esc(label)}</td><td>{esc(uname)}</td></tr>')
    if chosen:
        rows.insert(0, f'<tr><td><b>Seçilen (Senkronize)</b></td><td>{esc(chosen)}</td></tr>')
    rows_html = ''.join(rows)
    warn = ('<p class="note" style="color:#FF6B6B;">UYARI: Kaynak hesaplarda '
            'veri kaynağında farklı kullanıcı adları görüldü. En üstteki, '
            'bu senkronize veride "seçilen" olarak işaretlendiyse birincildir.</p>'
            if conflict else '')
    return ('<h3>Toplanan (Senkronize Edilen) Kullanıcı Adları</h3><p class="note">'
            'Aşağıdaki tablo, verileri senkronize edilen kaynak hesapların '
            'kullanıcı adlarını gösterir.</p>'
            + warn +
            '<table style="table-layout: auto;"><tr><th style="white-space: nowrap;">'
            '<b>Kaynak</b></th><th><b>Kullanıcı Adı</b></th></tr>'
            + rows_html + '</table>')


# -----------------------------------------------------------------------
# index.html modern karşılama sayfası
# -----------------------------------------------------------------------
INDEX_TILES = [
    ('chat_history.html', 'Sohbet Geçmişi', 'Gönderilen ve alınan sohbet mesajları, kayıtlar ve medya', '#FFFC00'),
    ('snap_history.html', 'Snap Geçmişi', 'Gönderilen, alınan ve okunan Snap\u2019lerin geçmişi', '#FF3B57'),
    ('saved_media.html', 'Saklanan Medya', 'Arşivdeki tüm kaydedilmiş sohbet medyaları (chat_media)', '#FF6B00'),
    ('memories_history.html', 'Anılarım', 'Kaydedilmiş anılar: medya dosyaları, tarih ve konumlar', '#00E5FF'),
    ('friends.html', 'Arkadaşlar', 'Arkadaş listesi ve ilişkiler', '#B388FF'),
    ('account.html', 'Hesap', 'Profil bilgileri ve senkronize hesaplar', '#66BB6A'),
    ('story_history.html', 'Story Geçmişi', 'Yayınladığın hikayelerin geçmişi', '#FFA726'),
    ('account_history.html', 'Hesap Geçmişi', 'Hesap etkinlikleri ve değişiklik geçmişi', '#EF5350'),
    ('user_profile.html', 'Kullanıcı Profili', 'Kullanıcı profili bilgileri', '#26A69A'),
    ('ranking.html', 'Sıralama & İstatistik', 'Sohbet ve snap istatistikleri', '#5C6BC0'),
    ('location_history.html', 'Konum Geçmişi', 'Konum bilgileri geçmişi', '#29B6F6'),
    ('snap_map_places_history.html', 'Snap Haritası Rotaları', 'Ziyaret edilen yerler ve rotalar', '#AB47BC'),
    ('subscriptions.html', 'Abonelikler', 'Abonelikler ve ödemeler', '#EC407A'),
    ('cameos_metadata.html', 'Cameos Meta Verisi', 'Cameos kayıtları', '#8D6E63'),
    ('bitmoji.html', 'Bitmoji', 'Bitmoji avatarları', '#FFD54F'),
    ('in_app_reports.html', 'Uygulama İçi Raporlar', 'Uygulama içi bildirim raporları', '#A1887F'),
    ('talk_history.html', 'Talk Geçmişi', 'Snapchat Talk aramaları geçmişi', '#4DB6AC'),
    ('search_history.html', 'Arama Geçmişi', 'Arama geçmişi', '#7986CB'),
    ('feature_emails.html', 'Özellik E-postaları', 'Özellik açıklamaları ve e-posta bildirimleri', '#9E9D24'),
    ('faq.html', 'Sık Sorulan Sorular', 'Veri indirme ve içerikle ilgili SSS', '#FDD835'),
    ('in_app_surveys.html', 'Uygulama İçi Anketler', 'Uygulama içi anket geçmişi', '#26A269'),
    ('snapchat_ai.html', 'My AI', 'My AI ile yapılan sohbetler', '#29B6F6'),
    ('terms_history.html', 'Şartlar Geçmişi', 'Hizmet şartları geçmişi', '#6D4C41'),
]

_GHOST_IMG_TAG = GHOST_SVG_INLINE.format(size=64)


def build_index(out_html, synced_data, chat_dict, snap_dict, self_username):
    media_n = len(listdir(os.path.join(synced_data, CHAT_MEDIA_DIR)))
    mem_n = len(listdir(os.path.join(synced_data, MEMORIES_DIR)))
    chips = [
        ('Kullanıcı', self_username or '-'),
        ('Sohbet', f'{len(chat_dict)} konuşma'),
        ('Snap', f'{len(snap_dict)} konuşma'),
        ('Medya', f'{media_n} dosya'),
        ('Anılar', f'{mem_n} dosya'),
    ]
    chip_html = ''.join(
        f'<span class="chip"><span class="chip-label">{esc(l)}</span><span class="chip-val">{esc(v)}</span></span>'
        for l, v in chips)
    cards = []
    for rel, title, descr, color in INDEX_TILES:
        if os.path.isfile(os.path.join(out_html, rel)):
            cards.append(
                f'<a class="tile" href="html/{esc(rel)}">'
                f'<div class="tile-accent" style="background:{esc(color)}"></div>'
                f'<h3>{esc(title)}</h3><p>{esc(descr)}</p></a>')
    cards_html = '\n'.join(cards)
    footer = '<p class="footer">Bu sayfa <b>sync.py</b> tarafından üretildi · '
    footer += '<a href="backups/index.html" style="color:#FFFC00;">senkronizasyon geçmişi</a></p>'
    return f'''<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Snapchat Veri Arşivi</title>
<style>
*,*::before,*::after{{box-sizing:border-box}}
body{{margin:0;font-family:"Avenir Next","Helvetica Neue",Arial,sans-serif;background:#0b0d12;color:#eee}}
.hero{{padding:48px 32px 36px;background:linear-gradient(135deg,#111318,#1a1d25)}}
.hero-inner{{max-width:1100px;margin:0 auto;display:flex;align-items:center;gap:28px;flex-wrap:wrap}}
.ghost-logo{{background:#FFFC00;border-radius:22px;padding:12px;display:flex;align-items:center;justify-content:center;flex-shrink:0}}
.hero h1{{margin:0 0 6px;font-size:28px;color:#fff}}
.hero p{{margin:0;color:#bbb;font-size:15px;max-width:720px;line-height:1.5}}
.chips{{max-width:1100px;margin:24px auto 0;padding:0 32px;display:flex;flex-wrap:wrap;gap:12px}}
.chip{{background:#1d2028;border:1px solid #2a2d36;border-radius:40px;padding:10px 16px;display:inline-flex;gap:8px;align-items:center;font-size:13px;color:#ddd}}
.chip-label{{color:#aaa;font-weight:500}}
.chip-val{{font-weight:700;color:#fff}}
.grid{{max-width:1100px;margin:28px auto 0;padding:0 32px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px}}
.tile{{text-decoration:none;color:#fff;background:#16181f;border:1px solid #222;border-radius:16px;overflow:hidden;display:flex;flex-direction:column;transition:transform .15s,box-shadow .15s,background .2s}}
.tile:hover{{transform:translateY(-3px);box-shadow:0 10px 24px rgba(0,0,0,.45);background:#1c1e26}}
.tile-accent{{height:6px;width:100%}}
.tile h3{{margin:12px 14px 4px;font-size:17px;color:#fff}}
.tile p{{margin:0 14px 14px;font-size:13px;color:#aaa;line-height:1.45}}
.empty{{padding:48px 32px;color:#666;font-size:15px;max-width:1100px;margin:0 auto}}
.footer{{max-width:1100px;margin:32px auto 0;padding:0 32px 48px;font-size:12px;color:#666;text-align:center}}
[data-theme="light"] body{{background:#f5f5f7!important;color:#222!important}}
[data-theme="light"] .hero{{background:linear-gradient(135deg,#e8e8ea,#f0f0f2)!important}}
[data-theme="light"] .hero h1{{color:#111!important}}
[data-theme="light"] .hero p{{color:#555!important}}
[data-theme="light"] .chip{{background:#fff!important;border-color:#ddd!important;color:#333!important}}
[data-theme="light"] .chip-label{{color:#666!important}}
[data-theme="light"] .chip-val{{color:#111!important}}
[data-theme="light"] .tile{{background:#fff!important;border-color:#ddd!important;color:#222!important}}
[data-theme="light"] .tile:hover{{background:#f0f0f2!important}}
[data-theme="light"] .tile h3{{color:#111!important}}
[data-theme="light"] .tile p{{color:#555!important}}
[data-theme="light"] .empty{{color:#888!important}}
[data-theme="light"] .footer{{color:#999!important}}
[data-theme="light"] .theme-btn{{background:#1e2028!important;color:#FFFC00!important;border-color:rgba(255,255,255,.2)!important}}
</style></head>
<body>
<header class="hero"><div class="hero-inner">
<div class="ghost-logo">{_GHOST_IMG_TAG}</div>
<div><h1>Snapchat Veri Arşivi</h1>
<p>Tüm Snapchat verilerin tek yerden: sohbetler, snapler, anılar, medya ve daha fazlası.</p></div></div></header>
<div class="chips">{chip_html}</div>
<div class="grid">{cards_html}</div>
{'' if cards_html else '<div class="empty">Henüz sayfa üretilmedi.</div>'}
{footer}
{THEME_BTN}
{THEME_JS}
</body></html>'''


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
    fab = ''
    n_media = cards.count('data-modal-src')
    if n_media:
        fab = ('<button class="media-fab" '
               'onclick="if(window.openMediaModal)window.openMediaModal();">'
               '<span class="fab-dot"></span>Medya (' + str(n_media) + ')</button>')
    body_close_idx = suffix.find('</body>') if suffix else -1
    if body_close_idx != -1:
        pre_body = suffix[:body_close_idx]
        post_body = suffix[body_close_idx:]
    else:
        pre_body = suffix
        post_body = '</body></html>'
    full_html = prefix + MODERN_CSS + cards + MODAL_HTML + fab + THEME_BTN + pre_body + MODAL_JS + THEME_JS + post_body
    return translate_chrome(clean_html_page(full_html, '../../index.html'))


def _mem_card(r, fname, memories_rel_base):
    """Tek bir anı galeri kartı üretir."""
    src = f'{memories_rel_base}/{fname}'
    is_vid = fname.lower().endswith('.mp4')
    data_type = 'video' if is_vid else 'image'
    date = r.get('Date', '')
    location = r.get('Location', '')
    media_type = r.get('Media Type', '')
    src_account = r.get('_src_account', '')
    cap_parts = [p for p in [date, media_type, location] if p]
    cap = ' | '.join(cap_parts)
    if is_vid:
        media_content = (f'<div style="position:relative;">'
                         f'<video class="thumb-vid" src="{esc(src)}#t=0.1" preload="metadata" muted playsinline></video>'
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
        + (f'<div class="src-account-badge">@{esc(src_account)}</div>' if src_account else '') +
        '</div></div>')


def _strip_modern_css(s):
    """Referanstan, önceki bir çalıştırmada eklenmiş TÜM MODERN_CSS bloklarını
    kaldırır. Böylece yeniden üretilmiş bir sayfa referans olarak kullanılsa
    bile stil bloğu üst üste binmez (idempotentlik)."""
    sig = '/* --- Modern UI Ekleri --- */'
    while sig in s:
        i = s.find(sig)
        style_start = s.rfind('<style>', 0, i)
        if style_start == -1:
            return s
        style_end = s.find('</style>', i)
        if style_end == -1:
            return s
        s = s[:style_start] + s[style_end + len('</style>'):]
    return s


def inject_leftmenu_nav(html, href):
    """Sol panel kaldırıldığı için bu fonksiyon sayfayı doğrudan temizler."""
    return clean_html_page(html, href if href.startswith('..') else '../index.html')


def build_saved_media(html_dirs, rel, media_dir, owner_index):
    """saved_media.html — 'Saklanan Medya' galerisini içeren bağımsız sayfa.
    Sol menüdeki 'Saklanan Medya' bağlantısı bu sayfayı açar."""
    refp = find_ref(html_dirs, rel)
    if not refp:
        print(f'   UYARI: {rel} referansı bulunamadı!')
        return None
    ref = _strip_modern_css(norm(read_text(refp)))
    bidx = ref.find('<div style="border: ridge')
    if bidx == -1:
        bidx = ref.find('<div class="rightpanel">')
    prefix = ref[:bidx] if bidx != -1 else ''
    bdx = ref.find('</body>')
    suffix = ref[bdx:] if bdx != -1 else ''
    # Başlık + açıklamayı bu sayfaya özel yap
    h1 = prefix.find('<h1>')
    imp = prefix.find('<p class="important"></p>')
    if h1 != -1 and imp != -1:
        prefix = (prefix[:h1] +
                  '<h1>Saklanan Medya</h1>' +
                  '<p><p>Arşivdeki kaydedilmiş sohbet medyaları (chat_media/). '
                  'Sahibi biliniyorsa yön (Ben / Kişi), konuşma ve tarih '
                  'gösterilir; bilinmiyorsa tarih görünür.</p></p>' +
                  '<p class="important"></p>' +
                  prefix[imp + len('<p class="important"></p>'):])
    cards = _saved_media_cards(media_dir, owner_index, '../chat_media')
    if not cards:
        return None
    page_size = 75
    total = len(cards)
    total_pages = (total + page_size - 1) // page_size
    # Tüm kartları sayfalara böl
    pages = [cards[i:i + page_size] for i in range(0, total, page_size)]
    # İlk sayfa HTML'i
    first_page_html = ''.join(pages[0]) if pages else ''
    # Kalan sayfaları JSON olarak sakla (sayfa 2'den itibaren)
    rest_pages = pages[1:] if len(pages) > 1 else []
    rest_json = json.dumps(rest_pages, ensure_ascii=False)
    # Pagination bar HTML (üst ve alt için ortak fonksiyon)
    def pager_bar_html(bar_id, current_page=1):
        btns = []
        for p in range(1, total_pages + 1):
            active_cls = ' active' if p == current_page else ''
            aria_curr = ' aria-current="page"' if p == current_page else ''
            btns.append(f'<button class="page-btn{active_cls}" data-page="{p}"{aria_curr}>{p}</button>')
        btns_html = ''.join(btns)
        return (f'<div class="sm-pager" id="{bar_id}">'
                f'<span>Sayfa {current_page} / {total_pages} ({total} medya)</span>'
                f'<div class="page-btns">{btns_html}</div>'
                f'</div>')
    # İlk sayfa pager'ları (üst + alt)
    pager_html = (pager_bar_html('sm-pager-top', 1)
                  + '<div class="gallery-grid" id="sm-grid">' + first_page_html + '</div>'
                  + pager_bar_html('sm-pager-bottom', 1))
    gallery = (pager_html
               + '<script type="application/json" id="sm-rest">'
               + rest_json + '</script>')
    full_html = (prefix + MODERN_CSS + gallery + MODAL_HTML + THEME_BTN
                 + RIGHTPANEL_CLOSE + MODAL_JS + PAGER_JS + THEME_JS + suffix)
    return translate_chrome(clean_html_page(full_html, '../index.html'))


def _mem_card_fallback(fname, rel_base, src_file, account=''):
    src = (rel_base or '') + '/' + fname if rel_base else fname
    is_vid = fname.lower().endswith('.mp4')
    media_content = (f'<div style="position:relative;"><video class="thumb-vid" src="{esc(src)}#t=0.1" preload="metadata" muted playsinline></video><div class="play-icon"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg></div></div>') if is_vid else f'<img class="thumb" src="{esc(src)}" loading="lazy" alt="medya">'
    return (f'<div class="media-card" data-modal-src="{esc(src)}" '
            f'data-modal-type="{"video" if is_vid else "image"}" data-modal-caption="{esc(fname)}">'
            + media_content +
            f'<div class="meta"><div class="date">{esc(fname[:10])}</div><div class="loc">disk</div></div></div>')


def extract_username_from_ref(html_dirs):
    """Referans HTML'lerden kullanıcı adı tahmini (hesap rozeti için)."""
    dirs = html_dirs or []
    for d in dirs:
        for root, dirs, files in os.walk(d if os.path.isdir(d) else '.'):
            for f in files:
                if f in ('index.html', 'account.html', 'user_profile.html'):
                    try:
                        text = norm(read_text(os.path.join(root, f)))[:2000]
                        # Snapchat çıktılarında genellikle kullanıcı adı h1/h2 veya meta'da
                        m = __import__('re').search(r'(?:Kullanıcı|User|Profile)[^<]{0,30}([A-Za-z0-9_.-]{3,30})', text, __import__('re').I)
                        if not m:
                            m = __import__('re').search(r'>([A-Za-z0-9_.-]{3,30})<', text)
                        if m and m.group(1) and any(ch.isalpha() for ch in m.group(1)) and len(m.group(1)) > 2:
                            return m.group(1)
                    except Exception:
                        pass
    return ''


def build_memories(html_dirs, rel, records, memories_rel_base='../memories',
                   memories_dir=None, account=''):
    """Tek hesap bazlı anılar — çoklu hesap birleştirme yasak."""
    refp = find_ref(html_dirs, rel)
    if not refp and html_dirs:
        for hd in html_dirs:
            if hd and os.path.isfile(os.path.join(hd, rel)):
                refp = os.path.join(hd, rel)
                break
    if not refp:
        # Tek kaynak (firstdata) durumda referans bulunamazsa boş başlat
        ref = ''
        prefix = '<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>Anılarım</title><style>body{font-family:sans-serif;background:#0b0d12;color:#eee;padding:20px}</style></head><body>'
        suffix = '</body></html>'
    else:
        ref = _strip_modern_css(norm(read_text(refp)))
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
    entries = []
    # Yeni hesap / başka dilden gelenlerde JSON kaydı eksik olabilir;
    # disk'teki dosyaları doğrudan da kabul et
    if not records and memories_dir and os.path.isdir(memories_dir):
        for fname in sorted(os.listdir(memories_dir), reverse=True):
            if fname.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.mp4', '.mov')):
                entries.append((fname[:10] if len(fname) > 10 else fname,
                                _mem_card_fallback(fname, memories_rel_base, fname, account=account or '')))
                used_files.add(fname)
    for r in records:
        url = r.get('Media Download Url') or r.get('Download Link') or ''
        mid = extract_mid_from_url(url)
        fname = media_map.get(mid) if mid else None
        if not fname:
            unmatched_recs.append(r)
            continue
        used_files.add(fname)
        entries.append((str(r.get('Date', '')), _mem_card(r, fname, memories_rel_base)))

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

# ------------------------------------------------------------------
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
                entries.append((str(r.get('Date', '')), _mem_card(r, fname, memories_rel_base)))

    # Yeni -> eski sıralama (tarihsiz kayıtlar en sonda görünür)
    entries.sort(key=lambda e: e[0], reverse=True)
    # Disk'te kalan ama JSON'da olmayan dosyaları da ekle (tüm görseller görünsün)
    if memories_dir and os.path.isdir(memories_dir):
        for fname in sorted(os.listdir(memories_dir), reverse=True):
            if fname.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.mp4', '.mov')) and fname not in used_files:
                used_files.add(fname)
                entries.append((fname[:10], _mem_card_fallback(fname, memories_rel_base, fname, account=account or '')))
        entries.sort(key=lambda e: e[0], reverse=True)
    gallery = '<div class="gallery-grid">' + ''.join(c for _, c in entries) + '</div>'
    content = prefix + MODERN_CSS + gallery + MODAL_HTML + THEME_BTN + RIGHTPANEL_CLOSE + MODAL_JS + THEME_JS + tail
    return translate_chrome(clean_html_page(content, '../index.html'))


def build_tablo(html_dirs, rel, merged, extra_sections=()):
    """friends / story / account / terms / snapchat_ai gibi 'h3 bölümlü'
    tablolu sayfaları üretir."""
    refp = find_ref(html_dirs, rel)
    if not refp:
        print(f'   UYARI: {rel} referansı bulunamadı!')
        return None
    ref = _strip_modern_css(norm(read_text(refp)))
    is_ai = rel.startswith('snapchat_ai')

    # Sağlam gövdeli tek bir HTML beklenir; birden çok </body> içeren bozuk
    # (örn. geçmiş koşularda birikmiş) referanslardan üretim yapılmaz —
    # sayfa aynen kopyalanarak korunur.
    if ref.count('</body>') != 1:
        print(f'   UYARI: {rel} referansı {ref.count("</body>")} adet </body> içeriyor; '
              'yeniden üretilmedi, kopya korunacak.')
        return None

    # Bölüm ayrıştırma
    h3s = list(re.finditer(r'<h3>[^<]*</h3>', ref))
    if not h3s:
        print(f'   UYARI: {rel} h3 bölümü içermiyor; build_tablo ile üretilemez.')
        return None

    def tr_h3(tag):
        """h3 etiketinin içindeki bilinen başlığı Türkçeye çevirir.
        Çeviri yapılmayan etiketler aynen korunur (HTML varlıkları bozulmaz)."""
        m = re.match(r'<h3>(.*)</h3>', tag, flags=re.S)
        if not m:
            return tag
        inner = m.group(1)
        translated = tr(inner)
        if translated == inner:
            return tag
        return '<h3>' + esc(translated) + '</h3>'

    # Son bölümün kuyruğu (</div><script>…</body></html> gibi) her sayfanın
    # 'suffix' kısmını oluşturur; segmentler oradan başlayan bölgeyi iki kez
    # üretmemesi için son bölüm tail_start'ta kesilir.
    ref_tables = list(re.finditer(r'</table>', ref))
    bod_ref = ref.find('</body>')
    tail_start = ref_tables[-1].end() if ref_tables else (bod_ref if bod_ref != -1 else len(ref))
    segments = []
    for i, m in enumerate(h3s):
        end = h3s[i + 1].start() if i + 1 < len(h3s) else tail_start
        if end <= m.start():
            continue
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
            out_parts.append(tr_h3(h3tag))
            # İngilizce intro paragrafları yerine Türkçe sabit metinler kullan
            _AI_INTRO_TR = {
                'My AI content': ('<p>Bu bölüm, My AI\'ye gönderdiğiniz ve aldığınız içerik bilgilerini içerir.'
                                  ' Sildiğiniz içerikler sistemlerimizden kaldırılması 30 güne kadar sürebilir.'
                                  ' My AI hakkında daha fazla bilgi için '
                                  '<a href="https://help.snapchat.com/hc/sections/13532188353428-My-AI">buraya</a>'
                                  ' bakabilirsiniz.</p>'),
                'My AI memory': '<p>Bu bölüm, My AI\'nin hafızasında sizinle ilgili sakladığı bilgileri içerir.</p>',
                'My AI İçeriği': '<p>Bu bölüm, My AI\'ye gönderdiğiniz ve aldığınız içerik bilgilerini içerir.</p>',
            }
            h3_inner = re.sub(r'<[^>]+>', '', h3tag).strip()
            tr_intro = _AI_INTRO_TR.get(h3_inner)
            if tr_intro:
                out_parts.append(tr_intro)
            elif intro and intro.strip() and not any(
                    phrase in intro for phrase in [
                        'This section includes information about content you have sent',
                        'This section includes the information that My AI has stored',
                        'Learn more']):
                out_parts.append(intro)
            out_parts.append(_snapchat_ai_cards(recs))
            if i != last_seg:
                end_table = seg.find('</table>')
                if end_table != -1:
                    out_parts.append(seg[end_table + len('</table>'):])
            continue
        rows_html = ''.join(_record_rows(r, header_cells, len(recs)) for r in recs)
        out_parts.append(tr_h3(h3tag))
        out_parts.append(intro) if intro else None
        if tab_open:
            out_parts.append(tab_open)
        if header_row:
            out_parts.append(_tr_th_content(header_row))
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
    # otomatik bölüm ekle (başlıklar Türkçe çevrilir)
    for key, info in keys_info.items():
        if key in used_keys or not info['records']:
            continue
        if not isinstance(info['records'][0], dict):
            continue
        rec = info['records'][0]
        cols = list(rec.keys())
        header_cells = cols
        th_cells = ''.join(
            '<th style="white-space: nowrap; overflow: hidden;"><b>' + esc(tr(c)) + '</b></th>'
            for c in cols)
        header_row = '<tr>' + th_cells + '</tr>'
        header_row = _tr_th_content(header_row)
        title = esc(tr(key))
        if is_ai:
            out_parts.append(f'<h3>{title}</h3>')
            out_parts.append(_snapchat_ai_cards(info['records']))
            continue
        rows_html = ''.join(_record_rows(r, header_cells, len(info['records'])) for r in info['records'])
        out_parts.append(f'<h3>{title}</h3><table style="table-layout: auto;">')
        out_parts.append(_tr_th_content(header_row))
        out_parts.append(rows_html)
        out_parts.append('</table>')

    # Sondaki kabuk: son </table>'den sonrası (</div></body> + script + 
    # </html>) aynen korunur; script iki kez yazılmaz.
    if ref_tables:
        suffix = ref[ref_tables[-1].end():]
    else:
        bdx = ref.rfind('</body>')
        suffix = ref[bdx:] if bdx != -1 else '</body>'
    content = ''.join(out_parts) + suffix
    # Ekstra bölümleri (örn. kullanıcı adları) sağ panel kapanmadan önce ekle
    if extra_sections:
        extra = ''.join(extra_sections)
        anchor = content.rfind('</div></body>')
        if anchor != -1:
            content = content[:anchor] + extra + content[anchor:]
        elif '<script' in content:
            anchor = content.rfind('<script')
            content = content[:anchor] + extra + '</div>' + content[anchor:]
        else:
            content = content + extra
    bdx = content.rfind('</body>')
    if bdx != -1:
        content = content[:bdx] + THEME_BTN + THEME_JS + content[bdx:]
    return content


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


def _tr_th_content(html):
    """HTML içindeki <th>...</th> metinlerini tr() ile çevirir."""
    def repl(m):
        inner = m.group(1)
        return '<th' + m.group(2) + '>' + esc(tr(inner)) + '</th>'
    # <th ...>içerik</th> formatını yakala
    return re.sub(r'(<th[^>]*>)([^<]*)(</th>)', lambda m: m.group(1) + esc(tr(m.group(2))) + m.group(3), html)


def _tr_th_content(html):
    """HTML içindeki <th>...</th> metinlerini tr() ile çevirir."""
    return re.sub(r'(<th[^>]*>)([^<]*)(</th>)', lambda m: m.group(1) + esc(tr(m.group(2))) + m.group(3), html)


def translate_chrome(html):
    """Sayfa kabuğundaki (sol menü, h1, giriş paragrafları) İngilizce metinleri Türkçeye çevirir.
    Sadece bilinen chrome metinlerini değiştirir; veri (sohbet isimleri, tarihler) dokunulmaz."""
    # 1) Sol menü <li><a>...</a></li> içindeki metinler
    def repl_li(m):
        before = m.group(1)
        inner = m.group(2)
        after = m.group(3)
        translated = tr(inner)
        if translated != inner:
            return before + translated + after
        return m.group(0)
    # <li...><a ...>metin</a>...</li> formatı
    html = re.sub(r'(<li[^>]*><a[^>]*>)([^<]+)(</a>)', lambda m: m.group(1) + tr(m.group(2)) + m.group(3), html)

    # 2) <h1>...</h1> (ilk h1, sayfa başlığı)
    def repl_h1(m):
        before = m.group(1)
        inner = m.group(2)
        after = m.group(3)
        translated = tr(inner)
        if translated != inner:
            return before + translated + after
        return m.group(0)
    html = re.sub(r'(<h1[^>]*>)([^<]+)(</h1>)', repl_h1, html, count=1)

    # 2b) <h1> içi HTML entity'li olabilir (örn. My Selfie & Cameos) - içeriği daha geniş yakala
    html = re.sub(r'(<h1[^>]*>)([^<]*(?:&[^<]*)*)(<\\/h1>)', repl_h1, html, count=1)

    # 3) <title>...</title>
    html = re.sub(r'(<title[^>]*>)([^<]+)(</title>)', lambda m: m.group(1) + tr(m.group(2)) + m.group(3), html)

    # 4) <p class="important">...</p> ve h1'den sonraki giriş paragrafları
    # Giriş paragrafları: h1 ile border/border-ridge arasında kalan metinler
    # (chat_history.html, snap_history.html gibi)
    return html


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


def _extract_zip_into(zip_path, target):
    """Zip'i hedef klasöre açar; zip tek bir üst klasör içeriyorsa içeriklerini
    üst klasörü kaldırarak hedef köküne yükseltir."""
    os.makedirs(target, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(target)
    entries = [e for e in os.listdir(target)
               if not e.startswith('__MACOSX') and not (e.startswith('.') and e != '.')]
    if len(entries) == 1 and os.path.isdir(os.path.join(target, entries[0])):
        inner = os.path.join(target, entries[0])
        for e in os.listdir(inner):
            sp = os.path.join(inner, e)
            dp = os.path.join(target, e)
            if not os.path.exists(dp):
                shutil.move(sp, dp)
        shutil.rmtree(inner, ignore_errors=True)


FIRSTDATA = 'firstdata'

def resolve_inputs(root):
    # olddata/newdata/synceddata/firstdata çözer; firstdata tek kaynak
    names = [OLDDATA, NEWDATA, SYNCEDDATA]

    # (eski docstring kaldırıldı — tek kaynak firstdata)
    # İlk defa veri getiriliyorsa only firstdata tek klasör olur
    first_folder = os.path.join(root, FIRSTDATA)
    if os.path.isdir(first_folder) or os.path.isfile(first_folder + '.zip') or (os.path.isfile(first_folder + '.zip') and not os.path.exists(first_folder)):
        if os.path.isfile(first_folder + '.zip'):
            print('   firstdata.zip bulundu; firstdata klasörüne genişletiliyor.')
            if not os.path.isdir(first_folder):
                _extract_zip_into(first_folder + '.zip', first_folder)
        print('   firstdata (klasör veya .zip) tek kaynak olarak kullanılıyor (ilk kurulum formatı).')
        return {FIRSTDATA: first_folder}

    names = [OLDDATA, NEWDATA, SYNCEDDATA]
    folder_of = {nm: os.path.join(root, nm) for nm in names}
    zip_of = {nm: folder_of[nm] + '.zip' for nm in names}
    # Bir arşiv tabanı zaten var mı? (var -> olddata sorulmaz)
    has_synced_base = (os.path.isdir(os.path.join(folder_of[SYNCEDDATA], JSON_DIR))
                       or os.path.isfile(zip_of[SYNCEDDATA]))

    def ask_for(nm):
        while True:
            ans = input(f'{nm}: hem klasör hem ZIP var. Hangisi okunsun? [1] '
                        f'{nm} klasörü  [2] {nm}.zip : ').strip().lower()
            if ans in ('2', 'zip', 'zip dosyası'):
                return 'zip'
            if ans in ('1', 'klasor', 'klasör', 'klasörü', 'folder') or ans == '':
                return 'folder'
            print('Geçersiz seçim; 1 (klasör) veya 2 (ZIP) girin.')

    resolved = {}
    sources = {}
    for nm in names:
        folder = folder_of[nm]
        zipped = zip_of[nm]
        has_folder = os.path.isdir(folder)
        has_zip = os.path.isfile(zipped)

        if nm == SYNCEDDATA:
            if has_folder:
                resolved[nm] = folder
                sources[nm] = 'klasör'
                continue
            if has_zip:
                print('   synceddata.zip bulundu; synceddata klasörüne genişletiliyor.')
                _extract_zip_into(zipped, folder)
                resolved[nm] = folder
                sources[nm] = 'synceddata.zip (klasöre genişletildi)'
                continue
            resolved[nm] = folder
            sources[nm] = 'yok'
            continue

        # olddata yalnızca ilk kurulumda rol oynar; arşiv tabanı varsa sorulmaz
        if nm == OLDDATA and has_synced_base:
            if has_folder:
                resolved[nm] = folder
                sources[nm] = 'klasör (yalnızca medya envanteri)'
            else:
                resolved[nm] = folder
                sources[nm] = 'yok'
            continue

        if not has_folder and not has_zip:
            resolved[nm] = folder
            sources[nm] = 'yok'
            continue

        use_zip = has_zip
        if has_folder and has_zip:
            use_zip = ask_for(nm) == 'zip'
        if use_zip:
            td = tempfile.mkdtemp(prefix=nm + '_tmp_')
            _TEMP_DIRS.append(td)
            print(f'   {nm}.zip açılıyor -> geçici klasör...')
            _extract_zip_into(zipped, td)
            resolved[nm] = td
            sources[nm] = nm + '.zip'
        else:
            resolved[nm] = folder
            sources[nm] = 'klasör'

    print('   Kullanılacak kaynaklar:')
    for nm in names:
        print(f'      {nm} -> {sources.get(nm, "?")}')
    return resolved


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    print('Kaynaklar denetleniyor (klasör / ZIP)...')
    resolved = resolve_inputs(root)
    # Tek kaynak firstdata varsa sadece onu kullan
    if FIRSTDATA in resolved:
        first_folder = resolved[FIRSTDATA]
        old_data = first_folder
        new_data = first_folder
        synced_data = os.path.join(root, SYNCEDDATA)
        has_old = has_new = os.path.isdir(first_folder)
        has_synced = False
    else:
        old_data = resolved[OLDDATA]
        new_data = resolved[NEWDATA]
        synced_data = resolved[SYNCEDDATA]
        has_old = os.path.isdir(old_data)
        has_new = os.path.isdir(new_data)
        has_synced = os.path.isdir(os.path.join(synced_data, JSON_DIR))

    if not has_old and not has_new:
        print('HATA: Ne olddata ne de newdata bulunamadı.')
        print(f'Beklenenler (programın kök dizininde): {OLDDATA}/ ya da {OLDDATA}.zip '
              f've {NEWDATA}/ ya da {NEWDATA}.zip')
        sys.exit(1)

    if not has_new:
        print('UYARI: newdata bulunamadı; sadece olddata işleniyor.')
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

    # Her kaynak klasörünü kullanıcı adına eşle (kaynak etiketleme için)
    src_usernames = {src: read_username(src) for src in json_sources}
    # Kullanıcı adları farklıysa etiketleme aktif olur
    unique_users = set(u for u in src_usernames.values() if u)
    do_tag = len(unique_users) > 1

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
                    if do_tag:
                        uname = src_usernames.get(src, '')
                        # Her mesaj listesine _src_account ekle
                        tagged = {}
                        for conv, msgs in data.items():
                            if isinstance(msgs, list):
                                tagged[conv] = [
                                    dict(m, _src_account=uname)
                                    if isinstance(m, dict) and '_src_account' not in m
                                    else m
                                    for m in msgs
                                ]
                            else:
                                tagged[conv] = msgs
                        data = tagged
                    agg = merge_thread(agg, data)
            merged_thread[fname] = agg
            continue
        agg = {}
        for src in json_sources:
            data = read_json_file(os.path.join(src, fname))
            if do_tag and data is not None:
                uname = src_usernames.get(src, '')
                data = _tag_records_with_source(data, uname)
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
    # Bilinen medya klasörleri
    for mdir in (CHAT_MEDIA_DIR, MEMORIES_DIR):
        for src in media_sources:
            s = os.path.join(src, mdir)
            if os.path.isdir(s):
                copy_tree(s, os.path.join(synced_data, mdir), label=mdir)
    # Snapchat ileride yeni kök medya klasörü eklerse kaybolmasın:
    # kaynak dizinlerdeki BİLİNMEYEN klasörleri de synceddata'ya kopyala
    _known_root_dirs = {JSON_DIR, HTML_DIR, CHAT_MEDIA_DIR, MEMORIES_DIR, BACKUPS}
    for src_root in media_sources:
        try:
            for entry in os.listdir(src_root):
                if entry in _known_root_dirs:
                    continue
                src_entry = os.path.join(src_root, entry)
                if os.path.isdir(src_entry):
                    copy_tree(src_entry, os.path.join(synced_data, entry), label=entry)
        except Exception:
            pass
    # html/ içindeki varlık klasörlerini de kopyala (Cameos, MyAI ve gelecektekiler)
    for html_src in (html_import_dirs if html_import_dirs else html_dirs):
        try:
            for entry in os.listdir(html_src):
                src_asset = os.path.join(html_src, entry)
                if os.path.isdir(src_asset):
                    copy_tree(src_asset, os.path.join(out_html, entry), label=entry)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # 5) HTML yeniden üretimi
    # ------------------------------------------------------------------
    print('\nHTML sayfaları yeniden üretiliyor...')

    # Medya klasörleri (hem ana sayfalardaki hem alt sayfalardaki galeriler
    # güncel dosyaları görsün)
    synced_chat_media = os.path.join(synced_data, CHAT_MEDIA_DIR) if has_synced else None
    new_chat_media = os.path.join(new_data, CHAT_MEDIA_DIR) if has_new else None
    old_chat_media = os.path.join(old_data, CHAT_MEDIA_DIR) if has_old else None
    disk_chat_media = synced_chat_media or new_chat_media or old_chat_media

    # Ana sayfalar (sohbet / snap listesi)
    # Saklanan medya galerisi için Media IDs -> (kaynak, konuşma, tarih,
    # gönderen, yön) dizini
    owner_index = build_media_owner_index(chat_dict, snap_dict)
    # Ana sayfa referansı hep ORİJİNAL indirmeden alınır (synceddata/html
    # içindeki önceki üretim CSS birikimine yol açar)
    thread_ref = html_import_dirs if html_import_dirs else html_dirs
    for rel in REGEN_THREAD_MAIN:
        is_chat = rel.startswith('chat')
        keys = chat_dict.keys() if is_chat else snap_dict.keys()
        sub_dir = 'chat_history' if is_chat else 'snap_history'
        label = 'Sohbet Geçmişi' if is_chat else 'Snap Geçmişi'
        content = build_thread_main(thread_ref, rel, keys, sub_dir, label)
        if content is not None:
            content = inject_leftmenu_nav(content, 'saved_media.html')
            write_if_different(os.path.join(out_html, rel), content)
            print(f'   {rel} -> {len(keys)} düğme')

    # Saklanan Medya — ayrı sayfa (sol menüden erişilir)
    sm_content = build_saved_media(thread_ref, 'chat_history.html',
                                   disk_chat_media, owner_index)
    if sm_content is not None:
        sm_content = inject_leftmenu_nav(sm_content, 'saved_media.html')
        write_if_different(os.path.join(out_html, 'saved_media.html'), sm_content)
        print('   saved_media.html güncellendi')

    # Alt sayfalar (sohbet / snap mesajları)
    chat_media_rel = '../../chat_media'
    snap_media_rel = '../../snap_media'  # snap_media yoksa kullanılmaz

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
            if content is not None:
                content = inject_leftmenu_nav(content, '../saved_media.html')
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
            content = inject_leftmenu_nav(content, 'saved_media.html')
            write_if_different(os.path.join(out_html, rel), content)
            print(f'   {rel} güncellendi')

    # Ek tablolu sayfalar (account dahil) — her koşuda yeniden üretilir;
    # account.html'e birleştirilen hesapların kullanıcı adları da eklenir.
    # Referans önce orijinal indirmeden (newdata/olddata), yoksa synceddata'dan.
    misc_ref = tablo_ref + ([os.path.join(synced_data, HTML_DIR)] if has_synced else [])
    for rel in REGEN_MISC:
        stem = rel[:-len('.html')]
        data = merged_regular.get(stem + '.json', {})
        extra = (_username_summary_section(user_meta),) if rel == 'account.html' else ()
        content = build_tablo(misc_ref, rel, data, extra_sections=extra)
        if content is not None:
            content = inject_leftmenu_nav(content, 'saved_media.html')
            write_if_different(os.path.join(out_html, rel), content)
            print(f'   {rel} güncellendi')
        else:
            # Yeniden üretilemeyen sayfa için en iyi mevcut kopyayı koru
            srcp = find_ref(misc_ref, rel)
            if srcp:
                shutil.copy2(srcp, os.path.join(out_html, rel))
                print(f'   {rel} kopya olarak korundu')

    # Tablosuz/h3'süz statik sayfalar: en yeni kaynaktan kopyalanır ve
    # modern stil eklenir (faq, in_app_surveys, feature_emails, search_history)
    for rel in REGEN_INJECT:
        content = build_inject_page(misc_ref, rel)
        if content is not None:
            content = inject_leftmenu_nav(content, 'saved_media.html')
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
    # firstdata gibi tek kaynakta html_dirs boş olabilir; yedek olarak synceddata/html ekle
    if FIRSTDATA in resolved and (not mem_ref or (isinstance(mem_ref, list) and len(mem_ref) == 1 and mem_ref[0] == html_dirs)):
        yedek_ref = os.path.join(synced_data or root, HTML_DIR)
        if os.path.isfile(os.path.join(yedek_ref, REGEN_MEMORIES)):
            mem_ref = [yedek_ref]
    content = build_memories(mem_ref, REGEN_MEMORIES, records,
                             memories_rel_base='../memories',
                             memories_dir=disk_memories,
                             account=self_username)
    if content is not None:
        content = inject_leftmenu_nav(content, 'saved_media.html')
        write_if_different(os.path.join(out_html, REGEN_MEMORIES), content)
        print(f'   {REGEN_MEMORIES} -> {len(records)} kayıt')

    # ------------------------------------------------------------------
    # 6) index.html — modern karşılama sayfası
    # ------------------------------------------------------------------
    print('\nindex.html modern karşılama sayfası üretiliyor...')
    index_content = build_index(out_html, synced_data, chat_dict, snap_dict,
                                self_username)
    write_if_different(os.path.join(synced_data, 'index.html'), index_content)
    print('   index.html güncellendi')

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
    # Bir konuşma için mevcut örneklerden mesaj türü ikonlarını toplar
    icons = {}
    for hd in html_dirs:
        p = os.path.join(hd, sub, f'subpage_{key}.html')
        ref = read_text(p)
        if ref:
            icons.update(extract_subpage_icons(ref))
    return icons


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        try:
            os.makedirs('__pycache__', exist_ok=True)
            with open('__pycache__/last_error.log', 'w', encoding='utf-8') as logf:
                import traceback
                logf.write('HATA: ' + str(e) + '\n[' + __import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M') + ']\n')
                logf.write(traceback.format_exc())
        except Exception:
            pass
        print('\n!!! HATA: ' + str(e))
        print('!!! Daha fazla detay: __pycache__/last_error.log (tek hesap, çoklu hesap yasak)')
        sys.exit(1)