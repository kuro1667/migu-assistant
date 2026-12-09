# プチプラネット（星布谷地）生物レーダー — 引き継ぎドキュメント

## 目的

DLL を注入せず、外部からの読み取り専用メモリ参照で、現在の星に出現している生物（日本語名 ＋ レア度 ＋ 数量）をリアルタイム表示する。

## 起動方法

| ファイル | 用途 |
|---|---|
| `radar.bat` | **通常利用**。自動で管理者権限へ昇格（UAC ダイアログ）、失敗時は通常権限で続行 |
| `radar_noelevate.bat` | 昇格せずに直接実行（デバッグ用） |
| `radar_preview.bat` | ダミーデータで UI をプレビュー（ゲーム未起動で画面調整する用） |

プログラム内部でも自動昇格を行う：非管理者の場合は `ShellExecuteW runas` で自身を再起動する（`--no-elevate` で無効化可能）。

## 機能一覧

### リアルタイム
- 3 つの統計カード：出現中の生物 / 種類数 / 表示中
- 検索（日本語名・ひらがな/カタカナ・中国語名・ID でリアルタイム絞り込み、ESC でクリア）
- レア度フィルター：すべて / 金 / 紫 / 白
- エリアのドロップダウン：全エリア / ヘシャ / タファ / スターランド特産 …
- リストはレア度 → 数量の順で並び、増減時に `+N` / `-N` を表示
- 左端にレア度カラーバー

### 履歴
- タイムライン：時刻 ＋ ＋/－ ＋ 名前 ＋ レア度 ＋ 数量
- レア度で絞り込み
- クリア / CSV 出力
- `history.json` に永続化（上限 800 件）

### 設定
- **外観**：ダーク / ライト / 透過 ＋ 不透明度スライダー（45–100%）
- **表示**：インスタンスのみ（既定オン）、ID を表示、エリアを表示、**図鑑収録の生物のみ表示（既定オン）**
- **ウィンドウ**：閉じる時にトレイへ最小化、管理者権限で起動（既定オン）、位置リセット

### その他
- 枠なし角丸ウィンドウ、タイトルバーでドラッグ移動、位置を記憶
- 最前面表示の切替（タイトルバーの ◉、ホバーでツールチップ表示）
- トレイアイコン：ウィンドウを表示 / 終了
- マウスホイールでスクロール（リアルタイム・履歴）
- レア度の配色はテーマに追従（ライトテーマでは「白」を #475569 に暗くしないと見えない）
- 履歴の CSV 出力

## 設定ファイル

`config.json`（exe と同じフォルダに自動生成）

```json
{
  "theme": "dark",        // dark / light / clear
  "alpha": 0.96,          // 0.45 ～ 1.0
  "show_id": false,
  "only_clone": true,
  "show_area": false,
  "only_codex": true,
  "hotkey_enabled": true,
  "hotkey": {"type": "key", "vk": 45, "mods": 0},
  "region": "すべて",
  "tray": true,
  "admin": true,
  "pos": [x, y],
  "size": [w, h]
}
```

## データファイル

| ファイル | 内容 |
|---|---|
| `id2ja.json` | ゲーム ID → 日本語名（339 件、日本語化で追加） |
| `ja_terms.json` | エリア・季節・時間帯・天気・図鑑グループ・レア度の日本語対応表（日本語化で追加） |
| `rarities.json` | ゲーム ID → 白/紫/金（元データ） |
| `id2cn.json` | ゲーム ID → 中国語名（元データ） |
| `id2area.json` | ゲーム ID → 出現エリア（元データ） |
| `user_rarity.json` | **手動上書き表、最優先**。キーは ID・日本語名・中国語名のいずれか |
| `config.json` | ユーザー設定 |
| `history.json` | 履歴 |

優先度：`user_rarity.json` > `rarities.json` > 内蔵 `CATEGORY_IDS` > ピンインによるフォールバック

元データの出典：原作者がまとめた図鑑一覧表（Excel、313 件中 304 件をマッチング済み）

## 技術的結論（検証済み。再試行不要）

| 項目 | 結論 |
|---|---|
| エンジン | Unity 2022.3.43f1 + IL2CPP |
| プロセス | PetitPlanet.exe、コードはすべて GameAssembly.dll 内 |
| 暗号化 | mhypbase.dll が metadata とリソースを暗号化。global-metadata.dat はメモリに常駐しない |
| GameObject 名 | オフセット **+0x50** の UTF-8 名前ポインタ |
| GameObject アクティブ | オフセット **+0x46** の m_IsActive |
| Transform | +0x28 が Transform を指すが、**ワールド座標は読めない** |
| 親ノード | +0x68 は自己参照で、シーン階層は読めない |
| ワールド座標 | **読めない**。Transform 本体、TransformHierarchy、Renderer コンポーネント配列、全メモリのページ単位 diff をすべて検証済み |

**そのため「現在のエリア」の正確な切り分けや画面 ESP は実現不可**（注入または画面 CV を使わない限り）。
レーダーが数えているのはプロセス内で読み込み済みかつアクティブな生物本体。Unity はオンデマンドで読み込むため、実際には可視範囲に近い。

## 主要な実装

```python
NAME_OFF = 0x50      # GameObject の名前ポインタ
ACTIVE_OFF = 0x46    # m_IsActive
```

スキャン手順：
1. UnityPlayer.dll の .rdata から vtable 候補（.text を指すポインタ）を抽出
2. メモリ全体からそれらの vtable を検索 → GameObject インスタンス一覧
3. 名前取得率 80% 以上かつ件数 3000 超のものを正しい vtable と判定
4. +0x50 の名前を走査し、`Cre_*` / `*_Cre_*` を抽出
5. +0x46 を読み、アクティブなもののみ残す
6. **パーツ／モーション系オブジェクトを除外**（以下の正規表現。これがないと数が 3～4 倍に膨らむ）

```python
r'_(lod\d?|lodroot|body|normalwing|effwing|wing|shadowfin'
r'|chibang|dimian|mat|idle|holdshrimp\w*|codex\w*|gallery\w*'
r'|simplified|emission|normal|diffuse|mask'
r'|struggle|move\w*|reach\w*|stand\w*|attack\w*|swim\w*'
r'|wanxiangguan|climb\w*|fly\w*|eat\w*|sleep\w*'
r'|[bdnse]|[owmcs]_?[dms]?)\b'
```

名前のパースは 3 形式に対応：
- `Cre_2biobeach_mifeng_lod0(Clone)`
- `Cre_4insect_xuechong`（数字と分類が分かれていない）
- `4insect_heifeng`（`Cre_` 接頭辞なし）

## 既知の問題

1. 約 200 件のアセット ID には名前がない（図鑑は 313 種、アセットには 504 の生物 ID がある）。元の ID ＋ フォールバックのレア度で表示
2. カテゴリ級 ID には個別の種名がない：`smallshadow`（魚影・小）、`shufu`（ダンゴムシ）などはコンテナ名で、1 対多のため細分化できない
3. 虹（Prismatic）はクライアント側に識別情報がないため、`user_rarity.json` で手動指定するしかない
4. エリアフィルターは図鑑の「出現エリア」に基づくもので、リアルタイムの位置ではない

## データ再生成スクリプト（原作者環境のみ・リポジトリ未収録）

```
xlsx_to_rarity.py   → Excel から rarities.json / id2cn.json を生成
xlsx_to_area.py     → id2area.json を生成
patch_manual.py     → ピンイン不一致の 12 件を補完
patch_final.py      → 最後の 5 件を補完
```

## パッケージ化

- PyInstaller の onedir 形式で動作確認済み（onefile は一時フォルダの権限問題で失敗）
- **windowed モードでは `sys.stdout is None` の対処が必須**（未対処だと print でクラッシュ。コード内で radar.log へリダイレクト済み）
- ビルド設定は `radar.spec`。GitHub Actions（`.github/workflows/build.yml`）で自動ビルド可能

## 過去のスクリプト（削除可）

`esp*.py`（座標 ESP、失敗）、`probe_*.py`（メモリ調査）、`ocr_*.py` / `extract_*.py`（初期の OCR、Excel に置き換え済み）、`find_*.py`
