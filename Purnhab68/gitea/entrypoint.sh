#!/bin/bash

echo "=== Git Güvenlik Ayarları Yapılandırılıyor ==="
# Git'in sahiplik/izin uyuşmazlığı kontrolünü sistem genelinde devre dışı bırakıyoruz
git config --system --add safe.directory '*'

echo "=== İzinler Sabitleniyor ==="
# Tüm repo klasörlerinin sahibini kesin olarak Gitea'nın kullanıcısı yapıyoruz
chown -R git:git /data/git/repositories 2>/dev/null
chmod -R 755 /data/git/repositories 2>/dev/null

echo "=== Gitea Başlatılıyor ==="
exec su-exec git "$@"
