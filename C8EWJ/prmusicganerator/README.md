---
title: BM3 Auto Setlist
emoji: 🎛️
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# BM3Auto-KCC (Web版)

BeatMaker3 のセットリストを、曲/クリップを並べ替えて `.bm3` として生成するツールのWeb版。

**このSpaceには音源(wav)は一切含まれません。** 生成される `.bm3` は、元の音源ファイルへの
相対パス参照と、wavヘッダーから読んだフレーム数などの数値だけを持つ小さなバイナリで、
音声データそのものは含みません。ここにあるのは `data/bm3_index.json`（曲/クリップの
メタデータ）と `data/templates/*.bm3`（音声を含まない元プロジェクトファイル）のみです。

## 使い方

1. 「元プロジェクト」を選び、左の曲一覧から右の構成へドラッグして並べる
2. 「生成する」を押すと `.bm3` がダウンロードできる
3. ダウンロードしたファイルを、Mac の `BeatMaker3/Sessions/<出力名>/` フォルダに
   `<出力名>.bm3` として置く（元の音源フォルダと同じ `Sessions/` 直下に置くことで
   相対パス参照が解決する）
4. その `Sessions/<出力名>/` フォルダを iPad の BeatMaker3 に同期し、Load Session

## データの更新

Mac側で `tool/インデックス更新.command`（ローカル確認用）または
`tool/HF公開更新.command`（このSpaceへの反映）をダブルクリックすると、
`tool/push_to_hf.py` が最新の `bm3_index.json` と各プロジェクトの `.bm3` テンプレートを
Hugging Face Hub API 経由でこのSpaceの `data/` にアップロードします。アップロードが
完了すると、Space は自動的に再起動して新しいデータを読み込みます。

アプリのコード自体（`app.py`/`gui_remote.html`/`bm3/`）を更新した場合は、
`tool/hf_space/` の内容をこのSpaceのリポジトリへ改めてアップロードしてください
（`bm3/` は `tool/bm3/` のコピーです。エンジン側を変更したら
`cp -r ../bm3 .`（`tool/hf_space/` 内で実行）してから反映してください）。
