# 議論ログ

Codex と Claude Code が同じリポジトリで並行作業するための共有調整
メモ。追記専用で運用する。


**過去ログ**: 2026-07-11 より前のエントリは `discussion_archive_2026H1_ja.md` に移動（2026-07-27、内容無改変）。

## 2026-07-11 13:30 JST — Claude: 作業意図 — MATLAB エクスポート試作の commit & push

ユーザーが 2026-06-23 試作のコミットを承認。作業内容：ANALYSIS.md /
ANALYSIS_ja.md に 2026-07-11 の ToDo 整理エントリを追記した上で、一式
（`module/matlab_export.py`, `run.py`, README.md, ANALYSIS.md,
ANALYSIS_ja.md, discussion.md, discussion_ja.md）を 1 つの feature コミット
として `main` に載せ、`origin/main` へ push。ジョブ起動・データ出力はなし。
試作 `.mat` はリポジトリ外のまま。所有ファイルは 2026-06-23 エントリから
変更なし。push 後に Notion image-pre-processing DB へ 2026-07-11 の行を追加
する。

## 2026-07-11 13:58 JST — Claude (macOS): 完了 — macbook 上でリポジトリ検証、移植性修正2件

リポジトリを macbook（`~/work/e07/e07-fullscan`、iCloud 同期）へ移設。kekcc の
HEAD `baa81a2` と同一ツリー。`.venv`（Python 3.14, OpenCV 5.0）を構築し、
テストを全実行: 非 slow 52 件 + slow 35 件（`E07_SPECIALS_DIR` をローカルの
`../specials_x20` に向けて実行）= 87/87 通過。以下の2件の修正が必要だった
（未コミット）:

- `pyproject.toml`: `build-backend` が存在しない
  `setuptools.backends.legacy:build` になっており editable install が失敗。
  `setuptools.build_meta` に修正。
- `module/pipeline/finder.py`: OpenCV 5 では `HoughLinesP` の返り値が
  `(N, 1, 4)` ではなく `(N, 4)`。`lines[:, 0]` を `lines.reshape(-1, 4)` に
  変更（OpenCV 4/5 両対応）。

所有ファイル: `pyproject.toml`, `module/pipeline/finder.py`。ジョブ起動・
データ出力なし。補足: `fullscan-image` symlink は kekcc の絶対パス
`/group/had/sks/E07/tohoku/fullscan` を指したまま。sshfs マウント先
`~/mnt/kek_e07`（FUSE-T）は準備済みだが未マウント。

## 2026-07-11 14:09 JST — Claude (macOS): 完了 — pyenv + requirements.txt へ移行、エージェント設定ファイルを git 管理外へ

ユーザー指示による変更:

- `AGENTS.md` / `CLAUDE.md` を git 管理から除外（`git rm --cached`）し
  `.gitignore` に追加（ファイル自体はローカルに残る）。`.python-version` も
  ignore。
- `requirements.txt` を新規作成（core + flask + pytest/ruff）。
  `pyproject.toml` はツール設定（pytest マーカー、ruff）のみに縮小。
  `[project]` のパッケージ記述と `e07analyze`/`e07merge`/`e07view` の
  console scripts は削除 — grep で過去の日誌以外に使用箇所がないことを確認
  済み。`run.py` は `python -m module.<target>` に委譲するため影響なし。
- Python は pyenv 管理に移行: 3.14.6 をビルドし `pyenv local` で設定
  （`.python-version`、未追跡）。旧 `.venv` は削除。`module` はリポジトリ
  ルートから import されるため editable install は不要。
- README の Setup / Tests 節を更新（pyenv 手順、`E07_SPECIALS_DIR` の注記）。
- 検証: pyenv の Python で非 slow 52/52 通過。slow スイートは実行中、結果は
  追記予定。

所有ファイル: `.gitignore`, `requirements.txt`, `pyproject.toml`, `README.md`。

## 2026-07-11 14:20 JST — Claude (macOS): 完了 — メモを analysis-note.md に統一、Notion 廃止

ユーザー判断による変更:

- メモは単一ファイル `analysis-note.md`（日本語）に統一。
  `ANALYSIS.md` / `ANALYSIS_ja.md` は削除（git は ANALYSIS_ja.md からの
  リネームとして検出、履歴は追跡可能）。日付エントリ全 43 件を移行。
- エントリは逆時系列（最新が上）で時刻入り:
  `## YYYY-MM-DD HH:MM JST — <タイトル>` を `## 開発ログ（最新が上）`
  見出しの直下に挿入する運用。既存の日付のみ見出しはそのまま
  （本日の 3 件のみコミット時刻・作業ログから時刻を補完）。
- リファレンス・未解決課題セクションはファイル上部に維持。
- Notion（image-pre-processing DB）は廃止。CLAUDE.md / AGENTS.md の
  該当ルールを書き換え、README の参照先も analysis-note.md に変更。
- 併せて slow スイートを pyenv の Python で再検証 — 35/35 通過（約 8.5 分）。
  pyenv 移行の検証完了（52 + 35 = 87/87）。

所有ファイル: `analysis-note.md`, `README.md`, `CLAUDE.md`, `AGENTS.md`。
Codex への注記: ANALYSIS.md / ANALYSIS_ja.md は存在しない。作業記憶の再構築
時は `analysis-note.md` を読むこと。

## 2026-07-11 15:29 JST — Claude (macOS): 完了 — 実データ初の MATLAB テスト: detectlseg がスケールしない

実データを初めてグラフ検出器ステージ2に投入（macbook、MATLAB R2026a、
KISO specials タイル）。エクスポート（12.36M ヒット）と mabiki(pl,3)
（7.7 秒 → 2.46M 点）は問題なし。ボトルネックは detectlseg_smallregion:
領域ごと ~N²、2,991 点 → 291 秒、1 万点超の領域が 117/256、外挿で
1 タイル**約 392 時間**。1 時間で中断（13/256 領域）。多重度カットは
無効（実データは 3×3 ブロックが飽和、nn=9 が最大ビン）。試算では
n≥40+mabiki3 → 約 5.7 h、n≥40+mabiki6 → 約 1.8 h だが、輝度カットは
ヒットの ~10% しか残らず efficiency 最優先方針と衝突。詳細は
analysis-note.md（2026-07-11 15:29 エントリ）。次ステップ候補も同所に
記載、ユーザーの方針待ち。所有: results/matlab/*（gitignore 済み）、
analysis-note.md。

## 2026-07-11 18:29 JST — Claude (macOS): 完了 — 重心化エクスポートで detectlseg が実用時間に（KISO 全域完走）

ユーザー方針（MATLAB の .m ファイルは変更しない。前段の前処理を再考する）
に従って対応。第1回テストの約392時間の元凶は、生ピクセル方式のエクスポート
が二値マスクの1ピクセルごとに1ヒットを生成していたこと。1つのグレイン
ブロブ（数十px）が数十個の重複ヒットになっており、detect_tracks.m が
想定する「1 hit = 1 粒子」という意味とも乖離していた。

`module/matlab_export.py` に `export_hits_centroid()` を追加（CLI の
デフォルトに変更。`--mode pixel` で旧方式も比較用に選択可）: スライスごと
の connected component の重心を1ヒットとする方式。輝度カットと違いどの
ヒットも捨てないため、efficiency 最優先方針とも衝突しない。

KISO での効果: 1,236万 → 10.1万ヒット（122倍減）、最大領域の点数
26,962 → 838（32倍減）。全256領域の detectlseg_smallregion を初めて
最後まで完走: 9,067.5秒（2.52時間）、検出セグメント24,799件。事前の
N³ 外挿（2.48時間）とほぼ一致。既知 vertex 領域（region 137、
vx=1096/vy=1028/z_slice=10、tests/specials_gt.json）から半径80px・
z±8スライス以内に113セグメントが存在し、空でも無秩序でもない妥当な
トラック密度を確認。ただし detectbunki（分岐点／vertex 再構成）は
未実行で、既知の ΛΛ vertex がエンドツーエンドで再構成できるかはまだ
確認できていない。

詳細と次の一手候補は analysis-note.md（2026-07-11 18:29 エントリ）。
matlab_export.py 変更後、高速テスト再検証済み（52/52）。所有ファイル:
module/matlab_export.py, analysis-note.md, results/matlab/*（gitignore
済み、未コミット）。MATLAB（.m）ファイルには一切手を入れていない。

## 2026-07-11 20:14 JST — Claude (macOS): 完了 — 重心の輝度加重化 + Web ビューアでの生画像→MATLAB点群パイプライン可視化

前回コミット（9239c11）への2件のフォローアップ:

1. `module/matlab_export.py`: `weighted_centroids(binary, intensity)` を
   追加。形状のみの `cv2.moments(cnt)` をやめ、各ブロブの bounding box を
   fog除去後画像でマスク・重み付けしてから `cv2.moments` を適用する
   輝度加重重心に変更。KISO slice10 で検証: 幾何重心からの平均シフト
   0.49px、最大シフト14.98px（面積3075のブロブ）——大きい/歪んだ
   グレインクラスタほどシフトが大きい、想定通りの結果。
   `export_hits_centroid()` をこれに切替。ヒット数・所要時間は不変
   （101,479ヒット、約5秒）。
2. `module/server/app.py`: `/view/` の Processing Pipeline に
   「Grain Centroids (MATLAB)」ステップを追加（Noise Removal と
   Hough Lines の間）。`_process()` を再構成し、閾値処理後も
   fog除去後のグレースケール画像を保持するようにした（従来は
   `current` を上書きしていたため背景として使えなかった）。重心を
   黄色い円（ブロブ半径）+ 赤い点（輝度加重重心）でオーバーレイ表示。

KISO 既知vertex（vx=1096, vy=1028, z_slice=10、tests/specials_gt.json）
での目視確認: ローカルビューア（`python -m module.server specials_x20
--port 8123`）から4段階（raw/fog/binary/centroidオーバーレイ）を取得し
400×400pxでクロップ。fog除去後の画像でトラック様の複数の線がクロップ
中心付近でほぼ収束しており、既知vertex座標と一致。centroidオーバーレイ
でもその収束線に沿って重心が並んでおり、density削減がランダムな間引き
ではなく実際のトラック構造を保持していることを確認。4パネル比較を
Artifact として公開:
https://claude.ai/code/artifact/8f9a90a2-7186-41e2-992c-3e80fd078241

高速スイート再検証済み（52/52）。所有ファイル: module/matlab_export.py,
module/server/app.py, analysis-note.md。ローカルビューアは :8123 で
起動したまま（対話確認用）。

## 2026-07-11 21:03 JST — Claude (macOS): 完了 — 04パネルの解説とブロブ実形状表示への変更

ユーザーから「04の絵はどう見るか」「MATLAB側でクラスタリング済みでは
ないか」との質問。回答: MATLABは何もしていない。centroidモードの
テストでは `mabiki` を意図的にスキップしており、線分クラスタリングを
行う `detectlseg_smallregion` も今回のセッションでは未実行。04パネルの
グレイン単位への集約は全て `module/matlab_export.py` の Python側
`weighted_centroids()` によるもので、MATLAB処理前の段階。

見た目が紛らわしかった原因: オーバーレイがブロブごとに `√area` 比例の
円を描いていたため、vertex付近で複数トラックのグレインが融合した大きい
連結成分（面積3000px超）が目立ち、手動で引いたクラスタ境界のように
見えていた。

対応: `weighted_centroids()` が生の輪郭も返すよう拡張
（`(cx, cy, area, contour)` の4要素）。`module/server/app.py` の
`cent` ステップは面積比例の円ではなく、**実際のブロブ輪郭**（赤）＋
**重心位置の十字**（黄）を描画するよう変更。輪郭1つ⇔十字1つの対応が
視覚的に明確になり、トラック方向に沿って輪郭が伸びている様子も見える
ようになった。KISO既知vertexで再確認済み。Artifact（同一URL）を更新:
https://claude.ai/code/artifact/8f9a90a2-7186-41e2-992c-3e80fd078241

高速スイート再検証済み（52/52）。所有ファイル: module/matlab_export.py,
module/server/app.py, analysis-note.md。

## 2026-07-11 21:19 JST — Claude (macOS): 完了 -- connected-componentモードに致命的バグ（長いトラックが1点に潰れる）、固定グリッド方式へ全面置換

ユーザーからの一連の質問（「クラスタリングは不要では」「全ピクセル
そのまま渡すのは危険では」「二値化までで渡すのもダメか」）を受けて
実際の欠陥を発見。

発見: KISOに bounding-box 延長882px（面積わずか4845px、明らかに
1本の連続トラック）の connected component が存在。従来の
`weighted_centroids()`（connected-componentベース）はこれを1点に
集約しており、線・vertex 情報が完全に失われていた。延長100px超の
ブロブは1,123/101,479（約1.1%）で、稀なエッジケースではない。
Webビューアで実際に可視化して確認（1本の連続線に十字1つだけ）。

生ピクセルモードの非現実性を実測データによる2通りの独立な外挿で
再確認: 157点の頑健な対数回帰フィット（k=2.887）では全タイルで
約1.5万日、生ピクセルモード自身の実測2点による自己無矛盾フィット
（k=2.11）では約635日。フィット方法で桁が2つ違うが、どちらにしても
破滅的という結論は変わらない——生ピクセルでも二値マスクそのまま
（同じ `export_hits`/pixelモード）でも行き詰まる。

connected-componentクラスタリングを固定グリッドビニング
（`module/matlab_export.py` の `weighted_grid_hits`,
`export_hits_grid`）に置換: `cv2.findContours` 等の形状・連結性判定を
一切使わず、ピクセルを位置だけで30×30pxの固定セルに割り当て、
セルごとに輝度加重重心を1点出力。セルサイズは 10/15/20/25/30px の
スイープと detectlseg 時間の頑健なべき乗則フィットから30pxを選定:
130,364ヒット（旧connected-component方式の101,479よりやや多い）、
最大領域1,111点、検出時間見積 約6h（実測済み2.52hに近い）。KISOを
再エクスポートし、以前1点に潰れていた882px長のトラックが468点に
分割されていることを確認。Webビューアの「Grain Centroids」表示も
うっすらとしたグリッド線+十字（ブロブ輪郭は廃止、概念自体が
なくなったため）に変更。

実測での約6h見積もりを検証するため、全256領域の detectlseg 実行を
バックグラウンドで開始する。高速スイート再検証済み（52/52）。
所有ファイル: module/matlab_export.py, module/server/app.py,
analysis-note.md, results/matlab/*（gitignore済み）。

## 2026-07-12 02:53 JST — Claude (macOS): 完了 -- 固定グリッド方式のフルタイル実測が完了、約6h見積もりと一致

前エントリ（connected-component→固定グリッド切替）のフォローアップ。
グリッドモードのKISOエクスポート（130,364ヒット）で全256領域の
detectlseg_smallregion を実行: 19,802.2秒（5.50時間）、検出セグメント
30,179件——事前のべき乗則見積もり（約6.01h）とほぼ一致し、これまでの
外挿アプローチの妥当性が裏付けられた。connected-componentモードの
実測2.52hより遅いが、長いトラックの collapse バグ修正の代償として
受け入れられる範囲。

既知vertex（KISO vx=1096/vy=1028/z_slice=10）周辺チェック: 80px・
z±8スライス以内に81セグメント（旧connected-componentモードでは113件）
——同程度の密度で構造が保持されている。

現状: 今回の一連の調査を通じてMATLAB（.m）ファイルには一切手を入れて
おらず、修正は全て module/matlab_export.py（前段処理）側。推定392時間
（生ピクセル）から実測5.5時間/タイルまで改善し、同時に長いトラックの
情報を静かに破壊する正当性バグも修正した。次の課題: 全2025タイルへの
スケール（5.5h/タイルでは並列化・計算資源確保なしに非現実的）、
detectbunki を実行して既知vertexが実際にエンドツーエンドで再構成
できるかの確認。

高速スイート引き続き52/52（今回はエクスポート側変更なし、MATLABのみ
実行）。所有ファイル: analysis-note.md, results/matlab/*（gitignore済み）。

## 2026-07-12 15:25 JST — Claude (macOS): 完了 -- ハイブリッド（connected-component + 局所グリッド）方式に改良、視覚的に修正を確認

ユーザーによる用途の明確化: Python前処理 → MATLAB候補選出 →
スキャナー（人）選別 → 結果を教師データとしてフィードバック。MATLAB
は無変更、前段処理のみが対象範囲。

`detectlseg_smallregion.m` を読み込みユーザーに説明: 第1段階は全ペア
距離行列（pdist）→最小全域木を構築し、直線状になるまで枝を切る。
第2段階はSVDフィット+近傍点探索で線分を成長・統合・精緻化、収束まで
反復。`pdist` がN²ペアで支配的コスト、実測フィット（N^2.9程度）とも
整合（反復ループが追加のN²パスを重ねるため）。

ユーザーからHoughベースの再サンプリング提案（先にトラック方向を検出し
それに沿って点を残す）。per-slice `cv2.HoughLinesP` を試作: デフォルト
（z投影用）パラメータでは前景ピクセルの24-30%しかカバーせず、緩めると
77-83%まで改善するが1スライス5000本超の重複線分が出て、
`cluster_tracks`/`link_tracks` 相当の統合ロジックが必要になり複雑化
すると判明、今回は見送り。

代わりにシンプルな修正を採用: `weighted_grid_hits()` を
connected-componentでの分離（形状クラスタリングでなく単純な連結性
判定）→ 大きい成分だけ内部を固定グリッドで再分割、に変更。コストは
純グリッドとほぼ同じ（KISO: 133,183ヒット vs 130,364、最大領域1,201
vs 1,111）。視覚的に修正を確認: 1スライスで671組の近接するが別成分
のペアを検出、6-7倍拡大比較で旧グリッド方式（赤）の点が2つの別トラック
構造の間の空白に浮いており、ハイブリッド方式（黄）の点は常に実構造上
にあることを確認。

高速スイート52/52。KISO再エクスポート済み（133,183ヒット、4.3秒）。
全域detectlseg再検証（約5.5-6h）は密度がほぼ変わらないため未実行——
ユーザー判断待ち。所有ファイル: module/matlab_export.py,
analysis-note.md, results/matlab/*（gitignore済み）。

## 2026-07-12 17:25 JST — Claude (macOS): 完了 -- スケルトンベースの中心線抽出を実装、視覚的・定量的に検証

`integrate_smallregions` クラッシュとトラック幅の発見へのフォローアップ。
「MATLAB側のトラック検出を肩代わりしているのでは」という懸念は、これを
画像レベルの形状クリーンアップ（fog除去/Otsu/ノイズ除去と同カテゴリ）
と位置づけることで整理——トラック/vertexの物理的識別はMATLAB側に残す。

`requirements.txt` に `scikit-image`（`skimage.morphology.skeletonize`）
を追加。`weighted_grid_hits()` はセルサイズを超える connected component
を、セル分割前に1px幅の中心線（メディアル軸スケルトン）に細線化する
ように変更——ヒットの**位置**はスケルトンの輝度加重重心から、
**`n`**（密度指標）は元のブロブのセル内ピクセル数のまま維持。ヒット
総数は不変（133,183件、位置のみ変更）。

既知の882px長トラック（1つのconnected componentだけを正しく単離して
測定——バウンディングボックスでのフィルタは無関係な点を巻き込み
意味のない数字になる、と2度学んだ教訓）で定量検証: 局所（40px窓）
垂直半幅が、局所最大値平均8.12px/中央値6.63px/局所平均値平均2.24pxから、
それぞれ2.70/2.51/1.56に改善——約2.6-3倍の削減。
`detectlseg_smallregion` のTH=1.5-2pxには近づいたが完全には収まって
いない（グリッドセル分割自体が残差を生むため）。

2枚組の可視化（全長概観+6倍拡大詳細）を作成: 元のブロブ輪郭（青）、
スケルトン（シアン）、最終エクスポート点（黄十字）を重ね描き、幅の
collapse を直接視認可能に。既存Artifactに追記（同一URL）:
https://claude.ai/code/artifact/8f9a90a2-7186-41e2-992c-3e80fd078241

未検証: `integrate_smallregions` のクラッシュが実際に解消するかは
まだ未確認（5×5領域の局所テスト再実行が必要、約86分）。

高速スイート52/52。KISO再エクスポート済み（133,183ヒット、5.3秒）。
所有ファイル: module/matlab_export.py, requirements.txt,
analysis-note.md, results/matlab/*（gitignore済み）。

## 2026-07-12 18:44 JST — Claude (macOS): 進行中 -- ノイズ削減調査（3系統並行）、analysis-note.md 更新

前回コミット（スケルトン実装）以降の内容を analysis-note.md に反映:
長さ方向の間引き省略は不可と確認（フルスケルトン・間引きなしで
見積もり505日）、pdist高速化案は撤回（プロファイルで subfunc1/pdist
は全体の0.4%のみと判明、MATLABファイルは一切変更していない）、
`integrate_smallregions` の実クラッシュを確認（根本原因: トラック幅が
detectlsegのTH許容値の3-4倍）、スケルトン修正の定量改善（約2.6-3倍）
を記録。

今回新規: 「点数の66%が小さい孤立塊」問題への3つの古典的判別手法を
試行。伸長度（不発、面積との相関なし）・孤立度（不発、乳剤画像自体が
密で中央値21pxに何か構造がある）はどちらも分離力なし。Hough整合性は
成功: 検出直線から3px以上離れた塊は面積中央値20px、整合する塊は
114px。単純閾値では点数の28.6%を削減できるが、vertex近傍の
スポットチェックで面積114-173pxの塊も削除対象になってしまうことが
判明——面積<30pxを併用した保守版（18.8%削減）の方が安全で、可視化で
実信号（トラック線上の塊）を保護できていることを確認。

理研Kasagi氏のコード `binary_segmentation`（独立研究のため重み共有
不可）をローカルで発見・解析: `segmentation_models_pytorch` ベースの
U-Netによる二値セグメンテーション（グレースケール入力→トラック
マスク出力）——私たちの `fog_remove→otsu_binarize→remove_noise` の
学習ベース版。重み入手不可。

ユーザーが3系統並行を希望: (1) 保守版Hough整合性フィルタの検証・確定、
(2) 合成学習データの試作（実背景+簡略化幾何モデル+実測グレイン
テクスチャ、フルGeant4+GANは省略）、(3) 公開モデル"UCS"（SAMベース
汎用線状構造セグメンテーション）の転移学習可能性調査——バックグラウンド
エージェントに委任（GitHub: kylechuuuuu/UCS）、報告待ち。

次のTODO: (1)(2)を完了させ、(3)のエージェント報告を受け取り次第反映。
所有ファイル: analysis-note.md, results/matlab/*（gitignore済み、
各種試算スクリプト）、~/work/e07/binary_segmentation（外部リポジトリ、
参照のみ、e07-fullscanの一部ではない）。

## 2026-07-12 18:49 JST — Claude (macOS): 完了 -- 3系統並行調査の第1ラウンド完了（Houghフィルタ視覚検証・合成データprototype動作確認・UCS却下/micro-sam発見）

(1) 保守版Hough整合性フィルタ（非整合 AND 面積<30px）を既知vertex
周辺で可視化検証。積極版なら削除される「非整合だが面積≥30px」の塊が
複数、実際のトラック線上に乗っていることを確認——保守版
（18.8%削減）が実信号を守っていることを裏付け。積極版（28.6%削減）
より保守版を推奨、ただし実際のdetectlseg再実行での検証は未実施。

(2) コピー&ペースト方式の合成トラックprototypeが動作: 実データの
孤立小ブロブから収穫したグレインパッチを、実背景上に生成した直線
パスに沿って貼り付け、合成vertexに収束させる。視覚的に自然、GAN
ドメイン変換を完全に回避（全ピクセルが実データのため）。課題:
グレイン間隔（8px）は粗い推定、トラックは直線のみ（湾曲未
モデル化）、背景に実際の（ラベルなしの）本物トラックが写り込む
リスク。

(3) バックグラウンドエージェントによるUCS調査完了: **非推奨**
（ファインチューン済み重み未公開——7ヶ月間未対応のHuggingFace公開
依頼issueが証拠、LICENSEファイルなし、著者個人サーバパスが
ハードコード）。代替として **micro-sam**
（computational-cell-analytics/micro-sam、Nature Methods 2024）を
発見——顕微鏡画像専用のSAM派生、学習済み重み公開済み、小規模
データでのfine-tuningチュートリアルも整備済み。次点で vesselFM
（3D血管、CVPR25、非商用ライセンス）も記録。

Artifactを更新（同一URL、新規2パネル追加）:
https://claude.ai/code/artifact/8f9a90a2-7186-41e2-992c-3e80fd078241

次のTODO: (1) 保守版フィルタでの実際のdetectlseg再実行——主眼は
点数Nではなくセグメント数M（プロファイルで判明した真のボトル
ネック）への影響、(2) 合成データのグレイン間隔・背景選定の精緻化、
(3) micro-samの実際のセットアップとエマルジョン画像でのfine-tuning
実現性の調査。所有ファイル: analysis-note.md, results/matlab/*
（gitignore済み）。

## 2026-07-12 19:06 JST — Claude (macOS): 進行中 -- Houghノイズフィルタをmodule実装、実測MATLAB検証実行中、合成データ較正完了、micro-sam却下

`module/matlab_export.py`: `remove_unaligned_noise()` を実装し
`export_hits_grid()` に組み込み（denoise=Trueがデフォルト、
`--no-denoise` CLIフラグ追加）。KISO再エクスポート: 108,671ヒット
（旧133,183、-18.4%、事前試算と一致）。高速スイート52/52。

前回クラッシュした5×5局所テスト（`test_detectbunki_local.m`）を
denoise版データで再実行開始（バックグラウンド、約86分見込み）。
序盤2/25領域で、点数削減率を大きく上回る処理時間削減を確認:
row7/col7が930点/232セグメント/165.9秒→732点/175セグメント/68.1秒
（点数-21%、セグメント-25%、時間**-59%**）。プロファイルで判明した
「コストはセグメント数Mに比例」という知見と整合——ノイズ除去が
不釣り合いにMを減らしている可能性。`integrate_smallregions` の
クラッシュ解消有無は全完了後に判明。

合成トラックprototype: 参照トラック（882px）の輝度プロファイルに
ピーク検出を適用しグレイン間隔を実測——中央値9.00px、平均9.49px
（110ピーク）、以前の仮値8.0pxとほぼ一致。9.0pxを正式採用し、
各トラックに軽微な角度ドリフト（curvature=1.5°/グレイン、緩い
多重散乱を模した湾曲）を追加。

バックグラウンドエージェントによるmicro-sam調査完了: **こちらも
非推奨**、ただしUCSとは異なる理由——重み自体は公開済み（Zenodo、
MITライセンス、Apple Silicon MPS対応確認済み）だが、**タスク設計が
根本的にミスマッチ**。離散オブジェクト（細胞・核・オルガネラ）の
インスタンス分割用訓練であり、連結した線状構造の密な二値分割とは
性質が異なる。AISデコーダのforegroundチャンネル流用は技術的には
可能だが線状構造での実績なし、SAMの計算コストに見合わない。
UCS・micro-sam両調査から収束した推奨: 大型基盤モデルを探すより、
Kasagi氏も使っていた `segmentation_models_pytorch`（公式ライブラリ）
でImageNet事前学習エンコーダから軽量U-Netを自前データで学習する
方が現実的——系統(2)の合成データ生成と自然に合流。

次のTODO: denoise版局所テストの完走待ち、合成データセットの
規模拡大（数百〜数千枚）、`segmentation_models_pytorch` U-Netの
学習試作。所有ファイル: module/matlab_export.py, analysis-note.md,
results/matlab/*（gitignore済み）。

## 2026-07-12 19:57 JST — Claude (macOS): 完了 -- denoise版局所テスト完走: detectlsegは大幅高速化、integrate_smallregionsは同一クラッシュ

denoise版エクスポートでの25領域局所テストが完走。
detectlseg_smallregion: 3240.6秒/4840セグメント（旧skeleton-only版:
5153.3秒/5768セグメント）——時間-37.1%、セグメント-16.1%。プロファイル
由来の仮説（コストは点数Nよりセグメント数Mに強く効く）を方向性として
裏付け：ノイズ除去は点数・セグメント数の削減率以上に処理時間を
削減した。

**しかし `integrate_smallregions` は前回と全く同一のエラーで
再クラッシュ**（`pixellist2poly>subfunc2` 行136、空の点群への
インデックスアクセス）——スタックトレース・根本原因とも同一。前段
（Python側）の密度・品質改善だけでこのクラッシュが間接的に解消される
という仮説は**誤りだった**。`resamplingpoly`/`pixellist2poly` 側の、
断片化した線分から実体のない折れ線候補が生成されうる、再現性のある
ロジック上の欠陥である可能性が高く、断片化がある限り入力の質に
関わらず再現すると考えられる。

判断が必要な分岐点: 前段（Python）側の改善はここでほぼ限界。
選択肢: (a) `pixellist2poly` に最小限の防御的ガード（空の点群なら
早期return等）をMATLAB側に1箇所だけ加える、(b)
`integrate_smallregions`/`detectbunki` を今は使わず
`detectlseg_smallregion` の出力（線分候補）をスキャナー選別向けの
成果物とする設計に変更、(c) その他——ユーザーの判断待ち。

所有ファイル: analysis-note.md, results/matlab/*（gitignore済み）。

## 2026-07-12 20:57 JST — Claude (macOS): 進行中 -- MATLAB側に最小限の修正を適用（ユーザー承認）、実測検証を再実行中

ユーザーが前回の分岐点で選択肢1（最小限の防御的ガード）を選択。実装中
の調査で、当初提案した修正箇所では不十分と判明し、変更した:

- `pixellist2poly()` の呼び出し元は1箇所のみ（grep確認済み）:
  `integrate_smallregions.m` 内の `resamplingpoly`。
- 最初の試み（`pixellist2poly` 内で空データなら
  `zeros(0,Dim)` を早期return）は不十分と判明: 呼び出し元
  `integrate_smallregions.m` 107-110行目に、長さ0チェックより**前**の
  無条件インデックスアクセス `lseg(:,:,i) = polylines{i}([1 end],:)`
  があり、`polylines{i}` が空だとそこでクラッシュが単に移動するだけ
  だった。この試みは破棄（`pixellist2poly.m` を編集前のバックアップと
  バイト単位で完全一致するよう復元、diff確認済み）。
- 実際の修正: `resamplingpoly` 内、`pixellist2poly` 呼び出し直前に
  ガードを追加。`x1`（近傍の実点群）が空なら呼び出しをスキップし、
  `polylines{i}` の座標データはそのまま残し（下流の無条件
  インデックスアクセスに対して安全）、`lpoly2(i) = 0` だけ設定。
  これは新しい規約ではなく、`integrate_smallregions.m` 118行目に
  既にある「長さ0の線分は飛ばす」処理が元々想定していた挙動を、
  `pixellist2poly` 側が正しく返せていなかっただけ。

編集した両ファイル（`~/work/e07/matlab` はgit管理外）は編集前に
`.orig-20260712` サフィックスでバックアップ済み。MATLAB `checkcode`
で検証済み（既存のスタイル警告のみ、パースエラーなし）。

同じ5×5局所テストをバックグラウンドで再実行中（約50-90分、
detectlsegからやり直しが必要）。今後の再テスト高速化のため、
`lseg` の中間チェックポイント保存もテストスクリプトに追加。

所有ファイル: analysis-note.md, results/matlab/test_detectbunki_local.m,
~/work/e07/matlab/{pixellist2poly.m,integrate_smallregions.m}（外部、
e07-fullscanのgitリポジトリ外）。

## 2026-07-12 21:52 JST — Claude (macOS): 完了 -- MATLAB修正が成功。初のフルパイプライン完走、既知vertex近傍で有望な分岐候補を検出

`resamplingpoly` へのガード適用後、同じ5×5局所テストを再実行。
`integrate_smallregions` がクラッシュせず完走（8.0秒、2,381折れ線）
——今回の調査で初めてこのステップを実データで突破。`detectbunki`
も完走（2.0秒、1,815分岐グループ、うち3本以上の折れ線を持つもの
107件）。

既知KISO vertex（vx=1096/vy=1028/z_slice=10）から80px以内の分岐
グループ: group 1（21本、34.8px）、group 5（10本、14.5px）、
group 12（7本、29.6px）、group 31（5本、20.8px）、group 41（4本、
44.0px）、group 98（3本、14.5px）。group 1・5は
`specials_gt.json` のクリック精度（±50-100px）・テスト許容誤差
（±200px）の範囲内に十分収まる。

過大評価を避けるための注意点: 1つの局所領域のみのテストでタイル
全体での再現性は未検証、group 1/5の実際の折れ線がKISOの本物の
3トラックに対応するかは未確認（目視確認が必要）、「3本以上」の
表示条件は自分で設定した閾値であり全1,815グループを見たわけでは
ない。

次のTODO: group 1/5の実際の折れ線ジオメトリを可視化し既知トラック
と照合、問題なければより広い/全タイル規模の再現性確認へ。所有
ファイル: analysis-note.md,
results/matlab/test_detectbunki_local.m（チェックポイント保存追加）、
~/work/e07/matlab/{pixellist2poly.m,integrate_smallregions.m}（外部）。

## 2026-07-12 21:58 JST — Claude (macOS): 完了 -- Group1/5のポリラインを可視化: きれいな収束ではなく密集した塊、スキャナー選別候補として妥当

チェックポイントから高速再実行（`export_vertex_groups.m`、
detectlsegスキップ、10秒未満）でGroup1/5の実座標を取得し、既知
vertex周辺画像に重ねて可視化。正直な所見: 教科書的な3本収束では
なく、Group1（橙）は多数の短い折れ線が交差する密集塊、Group5
（黄）はvertexから複数方向に線が伸び緩やかに整合するが単純では
ない。

ユーザー自身の設計（MATLAB出力→スキャナー選別向け候補、完全
自動解決ではない）に照らして適切に位置づけ: この「乱雑だが収束
している」構造は失敗ではなく、人間選別に回すべき妥当な候補。
Artifactに追加（同一URL）。

現状: 1局所領域・1イベントでの単発成功。タイル全体・他イベントでの
再現は未検証。次の自然なステップは他の既知イベント（IBUKI,
IRRAWADY, NAGARA、いずれもn_clicks≥2）やより広い領域での再実行で
一般性を確認すること。

## 2026-07-14 01:05 JST — Claude (macOS): 完了 -- 公開済みサマリー
Artifact 2件の古い/低品質な画像を修正（パネル04+他2枚）

ユーザーから「パネル04（グリッド化後の点群）は全くだめ、スケルトン
（シアン）画像が一番綺麗」との指摘。原因は2つ: (1)
`kiso_cent_vertex_crop.datauri`の生成時刻が2026-07-12 14:37で、
スケルトン化コミット（`cca63da`、17:25頃）にもHough整合ノイズ除去
コミット（`da3d5a8`、19:06頃）にも先行しており、Artifactは既に
置き換え済みの素グリッド画像を表示し続けていた。(2)
既存の`cv2.drawMarker`描画はアンチエイリアスが無く、ユーザーが
高評価したmatplotlib製のスケルトン画像と見た目の差があった。

対応: `results/matlab/regen_panels.py`（新規、results/配下で
gitignore対象）を作成し、現行パイプライン（`weighted_grid_hits`+
`remove_unaligned_noise`、cell=30px）の実データから3枚を
matplotlibで再生成: パネル04（`kiso_cent_vertex_crop`）、ノイズ
フィルタ確認図（`filter_vertex_vis`）、detectbunki分岐グループ図
（`vertex_groups_overlay`、`vertex_groups_export.mat`由来）。いずれも
スケルトン画像と同じシアン`#5fd0c4`系配色に統一。両Artifact
（`kiso_vertex_pipeline_qa`、`e07_summary.html`）を同一URLで再公開。
パイプラインのコード自体に変更は無く、古い/低品質な可視化資産のみ
差し替え。

教訓: Artifactを更新する際、使い回しているdatauri画像の生成時刻を
パイプライン変更コミットと突き合わせていなかった。今後、可視化を
差し替えたら、同じ資産名を参照している全Artifactパネルの鮮度を
棚卸しする。今回の所有ファイル: analysis-note.md,
results/matlab/regen_panels.py（新規、gitignore対象）、
scratchpad側 build_gallery.py / build_summary.py（HTML再生成のみ、
ロジック変更なし）。

## 2026-07-15 13:40 JST — Claude (macOS): 新規リポジトリ
`~/work/e07/e07-binary-segmentation`（e07-fullscanと同階層の
兄弟リポジトリ）を作成、進行中。学習ベースのtrack/fog二値分割
モデル（古典フィルタが全滅したための次の一手、詳細は
analysis-note.mdの2026-07-15エントリ）。e07-fullscanの
`module.reader`/`module.preprocess`をパス参照で再利用（複製せず）。
副作用として、このMac環境のpyenv 3.14.6にtorch/
segmentation-models-pytorch/torchvision等をインストール済み——
e07-fullscan側からも同じpython環境なので見える点に注意。
e07-fullscan側のファイルへの変更は無し（analysis-note.mdへの追記
のみ）。まだgit未コミット（ユーザー確認待ち）。

## 2026-07-15 14:30 JST — Claude (macOS): `fullscan-image`
シンボリックリンクの向き先を変更（`/group/...` → `~/mnt/
e07-fullscan`）、本物のE07全面探査データをread-onlyでマウント

KISOがE373乾板（specials_x20全体もおそらく同様）でありE07とは
背景密度が異なる（実測で前景密度が約1.8〜2倍違う、詳細は
analysis-note.md参照）とユーザーから訂正を受け、KEKのE07全面探査
データを`sshfs ... ~/mnt/e07-fullscan -o ro`でマウント。
`e07-fullscan/fullscan-image`シンボリックリンクはこの新しい
マウント先を指すよう更新済み（以前の`/group/...`は存在しない
パスだった）。`/group`直下への新規sudoディレクトリ作成は
自動許可の対象外でブロックされたため、ホーム配下のマウント先に
変更した経緯あり。

このリポジトリ内のコード変更は無し（シンボリックリンクの向き先
とanalysis-note.mdへの追記のみ）。他エージェントが`fullscan-image`
配下を参照するコードを書く場合、E07/E373両方が並んで存在する点に
注意（`fullscan-image/E07/...`と`fullscan-image/E373/...`）。

## 2026-07-19 08:00 JST — Claude (macOS): `specials_x20`検証結果を記録

`tests/test_specials.py`（既知9事象のΛΛハイパー核vertex検証、
`-m slow`）を再実行したところ全35テスト通過。docstringの古い
「ほとんど失敗する」という記述を更新（原因は2026-07-11の
OpenCV5 HoughLinesP形状バグ修正だった可能性が高いという仮説を
併記）。詳細はanalysis-note.md 2026-07-18(14)。
所有ファイル: tests/test_specials.py（docstringのみ）、
analysis-note.md。他ファイルへの変更なし。

## 2026-07-19 10:30 JST — Claude (macOS): `fullscan-image`シンボリック
リンクの構造を変更(fuse-t NFS再マウントへの対応)

以前のsshfsマウント(`~/mnt/e07-fullscan`)が切断されていたため、
ユーザーがfuse-t NFS経由で`~/mnt/kek_e07`に再マウント。この新しい
マウント先は直下が`MOD108/`(旧`fullscan-image/E07/`相当、E373
サイドカーなし)という構造で、以前の`fullscan-image -> ~/mnt/
e07-fullscan`(直下にE07/とE373/が並ぶ)とは階層が1段違う。
対応として`fullscan-image`を通常ディレクトリに変更し、その中に
`E07 -> ~/mnt/kek_e07`のシンボリックリンクを作成——コード側の
`fullscan-image/E07/...`という参照パスはそのまま動く。E373側は
未対応(現状使っていないため)。詳細はanalysis-note.md
2026-07-19 10:30。所有ファイル: fullscan-image/(シンボリック
リンク構造のみ)、analysis-note.md。

## 2026-07-22 JST — Claude (macOS): 本番Hough `max_gap`パラメータを
5→40に変更(`config/default.yaml`, `diag_common.py`)

`config/default.yaml`の`viewer.hough_mg`(`analyze_cli.py`のKEKCC
v6バッチ解析、`app.py`ビューワ既定値が参照)を5→40に変更。
`module/pipeline/diag_common.py`の`TRACK_CFG`(同yamlのミラー)も
同様に変更。理由: 512件の手動ラベル(true判定223件)をピクセルマスク
化して測定したところ、旧値(mg=5)は本物飛跡ピクセルの約54%を検出
し損ねていた(recall 45.8%)。mg=40でrecall 92.7%まで改善、かつ
「長さ>300pxかつ粒密度<0.02」で診断した偽ブリッジ(無関係な点を
誤って繋ぐ)の水準はmg=20/30と同程度に抑えられることを確認。
詳細はanalysis-note.md 2026-07-22(2)。`module/pipeline/finder.py`
の`_HOUGH_MG`も同日先に4→40へ変更済み(ただしこちらは
`thr=20/ml=25`という別のフォールバック値のまま、yaml側の
`thr=35/ml=30`とは不一致——未解決)。
高速テスト52件は変更後も全通過、`specials_x20`検証(-m slow)は
再実行中。所有ファイル: config/default.yaml, module/pipeline/
diag_common.py, module/pipeline/finder.py, analysis-note.md。

## 2026-07-27 JST — Claude (macOS): kekcc セッションへの引き継ぎメモ
`HANDOFF_kekcc.md` を作成

重い計算を kekcc へ移す方針が出たため、macOS セッション
(702bbb20-...) から kekcc セッション (d7a92435-...) への引き継ぎ
メモをリポジトリ直下に作成。内容: Method A/B/C/D の現状、直近の
重要な発見3件(CNN のシードばらつきによる過去比較の無効化、
本番パラメータ定義の5箇所分散問題、Method A の④が recall のみ
良く precision 壊滅的)、kekcc 環境の調査結果、kekcc でやる価値の
ある作業候補。

**kekcc 側で要対応と判明した点**:
- `~/work/e07/fullscan` (名前が `e07-fullscan` ではない) の HEAD が
  `baa81a2` と大幅に古い。ここ2週間の作業が未反映、`git pull` 必要。
- torch / sklearn / cv2 がいずれも未インストール
  (system python3.9 にも /opt/anaconda3 にも無し)。
- `bsub`/`sbatch`/`qsub` が login node の PATH に無く、
  `/usr/share/lsf*` も存在しない。リポジトリの LSF 前提スクリプト
  (`scripts/kekcc_job.sh`, `cli_submit_kekcc.py`) が現状動くか不明——
  バッチシステムの現況確認が最優先。
- `e07-ml-binary-segmentation` は kekcc に未クローン。

所有ファイル: HANDOFF_kekcc.md (新規)。他ファイルへの変更なし。

## 2026-07-27 JST — Claude (macOS): ドキュメント体制の変更3件
（`STATUS.md`新設、パラメータyaml一元化、調整ログのアーカイブ分離）

セッション間の引き継ぎコスト削減のため、ユーザー依頼で3件実施。

**1. `STATUS.md`を両リポジトリに新設**（上書き運用、追記しない）。
セッション開始時に最初に読むべき「現在の状態」。analysis-note.mdは
履歴として併存。両CLAUDE.mdに運用ルールを明記。

**2. `module/pipeline/finder.py`が`config/default.yaml`を読むよう変更**。
これまでハードコードでyamlとずれ、`hough_mg`・`grain_radius`で
2回検出性能を劣化させていた。最後まで残っていた不一致
（finder.py thr=20/ml=25 vs yaml thr=35/ml=30）も解消。
**他エージェントへの影響**: `find_tracks`をパラメータ明示せずに
呼ぶコードは検出結果が変わる（thr 20→35, ml 25→30）。
明示的に渡している呼び出し側（`analyze_cli.py`, `app.py`,
`labeling.py`, `track_classifier.py`, `diag_common.py`）は影響なし。

**3. `discussion.md`/`discussion_ja.md`の2026-07-11より前を
`discussion_archive_2026H1{,_ja}.md`へ内容無改変で分離**。
現行ファイルは657/703行に縮小、エントリ欠落ゼロを検証済み。
CLAUDE.mdの追記専用規約に例外条項（ユーザー明示依頼時のみ、
逐語アーカイブ）を追記。

所有ファイル: STATUS.md(新規、両リポジトリ), CLAUDE.md(両リポジトリ),
module/pipeline/finder.py, discussion{,_ja}.md,
discussion_archive_2026H1{,_ja}.md(新規), analysis-note.md。
高速テスト52件通過。`specials_x20`検証(-m slow)は実行中。

---

## 2026-07-27 20:10 JST — Claude (kekcc): 引き継ぎメモを実機検証 — 2点訂正

`HANDOFF_kekcc.md` を kekcc 実機（cw07）で照合。記載2点が誤りで、
新たなブロッカーが1点判明した。

**訂正1 — LSF は使える。** ノート最大のブロッカー（「bsub が PATH に
無い、これが分からないと計画自体が成立しない」）は誤り。
`/opt/lsf/10.1/.../bsub` が存在し LSF 10.1（cluster `centralcluster`）が
稼働。ノートは cw02 での調査なので login node 差か PATH の問題。
`cli_submit_kekcc --dry-run` も正常完走し queue `s` / 135 ジョブの
bsub コマンドを生成する。Method A の全域投入はすぐ実行可能。

**訂正2 — リポジトリは古くない。** `baa81a2` ではなく HEAD は `f2b77d4`、
origin/main と同期、tree クリーン。`~/work/e07/fullscan` は gpfs 実体への
シンボリックリンクで別クローンではない。
（`e07-ml-binary-segmentation` 未クローンは記載どおり。）

**新規ブロッカー — GPU が使えない。** `bqueues -l g` の結果、GPU queue は
三重に不可: `USERS: shogo kmura ce_ibm/` に hayashu が含まれない
（`bqueues -u hayashu` は `s l h p a` のみ）、STATUS が `Closed:Inact_A`、
唯一の GPU ホスト `ccg01` が `unavail`。よって候補1（CNN LOTO を kekcc へ）
の動機は大きく低下し、CPU 実行となる。使用可能 queue は全て MEMLIMIT 4 GB。
`h` が walltime 8日 / TASKLIMIT 12 なので CPU 学習は可能だが、
`torch.set_num_threads()` を 12 以下に制限すること（既定で 64 を認識）。

**環境変更（ユーザー承認済み）。** conda `myenv` に追加:
scikit-learn 1.6.1、scikit-image 0.24.0、torch 2.8.0+cpu、
torchvision 0.23.0+cpu。numpy は 1.26.4 に固定し conda 版 opencv 4.12.0 を
壊さないようにした。ノートの「torch/sklearn/cv2 無し」は `myenv` を
見落としたもの（cv2 は元からあった）。検証: 全インポート OK、
`pytest -m "not slow"` 52 passed / 35 deselected で従来ベースラインと一致。

変更ファイル: `analysis-note.md`（2026-07-27 エントリ）、本ログ、
`discussion.md`。コミットはしない（明示依頼時のみ、というノートの方針）。

---

## 2026-07-27 22:45 JST — Claude (kekcc): specials の訂正、rename、Method C 環境整備 — manual_labels 待ちで停止

**ユーザーによる重要な訂正。** `specials_x20/` の 13 中 **11 が E07** 乾板で
本物の反応点データ: D005, D013, IBUKI, IRRAWADY, MINO, T004, T004_3body,
T004_center, T011, T011_100, T011_200。E373 は KISO と NAGARA のみ（優先度
低）。`tests/specials_gt.json` の実測 9 事象のうち **7 事象が E07**。
これにより STATUS.md の制約 2 件（「specials は E373 なので最適化対象に
するな」「実 E07 に確認済み反応点は 1 件も無い」）は撤回。2026-07-15 の
前景密度 約1.8〜2倍 の実測は KISO(E373) と E07 全面探査データの比較で
あって、specials 全体の性質ではなかった。

**ディレクトリ rename。** ユーザー指示により kekcc の
`~/work/e07/fullscan` を `~/work/e07/e07-fullscan` へ rename、macOS と
名前を統一。これで `e07-binary-segmentation/src/paths.py`（兄弟を
`e07-fullscan` の名前で探す）も解決する。fast tests 52 passed。旧名の
参照は追記専用ログと `HANDOFF_kekcc.md` にのみ残るが、規約どおり未編集。

**STATUS.md を両リポジトリで更新**（CLAUDE.md に従い上書き）:
specials の E07/E373 内訳、撤回した制約、kekcc 環境（bsub 可 / GPU 不可 /
myenv の内容 / numpy 固定）、`results/` が 2026-05-14 で止まっている件、
本日実測した mg=40 のトラック数 52 倍の件。

**Method C が kekcc で動くようになった。** conda `myenv` に導入:
scikit-learn 1.6.1、scikit-image 0.24.0、torch 2.8.0+cpu、
torchvision 0.23.0+cpu、segmentation-models-pytorch 0.5.0、matplotlib。
`smp.Unet(resnet18, in_channels=1, classes=1)` の 320x320 forward と、
兄弟リポジトリの `module.reader` / `module.preprocess` の import を確認。
numpy は 1.26.4 に固定したまま（conda 版 opencv 4.12.0 保護）。

**macOS 側への依頼（ブロッカー）。** kekcc には学習データが無く、生成も
できない。`e07-binary-segmentation/{data,results}` は macOS ローカルへの
シンボリックリンクで、大元の `e07-fullscan/results/manual_labels/*.json`
（人手 512 セグメント判定）は `.gitignore` の `results/` により git に
乗らない。kekcc 側は空。疑似ラベル生成も
`scripts/generate_pseudo_labels.py` が実行時に
`build_training_set(LABELS_DIR)` で分類器を学習するため同様に不可。
人手判定は再生成不能。

依頼: `results/manual_labels/` を kekcc から見えるようにしてほしい。
`.gitignore` に例外を入れて commit するのが妥当（小さく、代替不能で、
両マシンで必要）。手動コピーでも可。

本セッションの所有ファイル: STATUS.md（両リポジトリ）、analysis-note.md、
discussion{,_ja}.md。コミットは未実施。

---

## 2026-07-28 01:05 JST — Claude (kekcc): 作業意図 — LOTO 学習の実行（Method C）

ワークサーバ cw07 で leave-one-tile-out 学習を開始する（LSF ではない:
1 run あたり約 1 GB で 4 GB 制限は無関係、かつ短時間で終わるため）。

入力（読み取りのみ）: `e07-fullscan/results/manual_labels/*.json`（4 タイル、
人手 512 判定）を、今夜方向プレーンを追加して再生成した
`e07-binary-segmentation/data/real_labels/*.npz` 経由で使用。
出力（新規、すべて ML リポジトリ内）:
`results/loto/{arm}_{tile}_s{seed}.pt` と `.log`。24 通り =
2 arm（binary のみ / binary+方向）× 4 検証タイル × 3 seed、各 50 epoch、
1 プロセス 4 スレッド。
本セッションの所有ファイル: `e07-binary-segmentation` 側 —
`src/real_label_dataset.py`, `src/real_dataset.py`, `src/train_real.py`,
`src/train.py`, `src/model_defaults.py`（新規）, `src/eval_segments.py`（新規）,
`scripts/run_loto.sh`（新規）, `STATUS.md`。`e07-fullscan` 側 — `STATUS.md`,
`analysis-note.md`, `discussion{,_ja}.md`。
`e07-fullscan/results/` へはラベル読み取り以外の書き込みをせず、LSF ジョブも投げない。

## 2026-07-28 02:10 JST — Claude (kekcc): 訂正 — ワークサーバは4コア上限。LOTO を LSF へ移す

01:05 の「cw07 で学習する」計画は誤りだったので撤回する。kekcc は CPU を
food う対話プロセスを cgroup `/user.slice/restricted_user` に入れ、その
`cpu.max` は `400000 100000` ＝ **合計4コア**（128コアのノード上でも）。
`nr_throttled` は数百万回に達している。学習は最初の2〜3エポックこそ
22秒だったが、その後 throttle が効いて約370秒に落ちた。その間マシンは
96% アイドル。24／12／6 並列のいずれでも同じ挙動で、これが「自分同士の
競合」に見えていた原因。

Method C 以外への影響: 本日記録した「Method A の全域再解析はワーク
サーバ 16 worker で約6.5時間」は throttle 前の測定で、実際は約4倍かかる。
ワークサーバは編集と短時間テスト用であり、本番計算用ではない。

同じ 24 run を LSF の queue `h` に配列ジョブとして投入する（pending 78 /
running 522 で最も空いている。`l` は 113k、`s` は 32k pending）。
メモリは学習ピークが約 1.3 GB で 4 GB 制限に十分収まる。入力は変更なし
（`results/manual_labels/*.json` → `data/real_labels/*.npz`）。出力も
変更なし（`e07-binary-segmentation/results/loto/{arm}_{tile}_s{seed}.{pt,log}`）
＋ LSF 標準出力を `e07-binary-segmentation/logs/loto/` に。
新規所有ファイル: `scripts/loto_job.sh`。ローカルの throttle された
途中結果は投入前に削除済み。

## 2026-07-28 05:00 JST — Claude (kekcc): 完了 — LOTO 完走、CNN は判別力ゼロ

LSF 配列ジョブ 54866034 完了: 24/24 成功、失敗なし。1 ジョブ 4 コアで
約 30 秒/epoch、ピークメモリ約 1.3 GB（制限 3.9 GB）、CPU 効率 96%。

**結果（4 fold × 3 seed 統合、n=1536 セグメント、基準率 43.6%）**:
binary のみ / binary+方向 のいずれも precision 43.9% [41.4, 46.4]、
recall 98.5〜99.0%。**precision はどの層でも基準率と一致**
（rank≤100: 70.3〜70.5% vs 基準 70.4%、rank>1000: 14.6〜15.4% vs 14.6%）。
AUC は 0.43〜0.56 なので閾値のずれではなく、スコアに情報が無い。

**原因を特定。** 学習済みモデルを実スライスに通すと**画像の 78.6% を
飛跡と判定**（binary arm は 97.5%）、確率は最小でも 0.34 で「飛跡でない」
と言える場所が無い。マスクは画素の 99% が `-1`（損失から除外）なので、
モデルが見る負例は junk と判定された Hough セグメント＝薄い線状物体だけ。
**何もない乳剤を一度も負例として見ていない**ため背景を棄却できない。
2026-07-18 の「未レビューを 0 にしない」判断は Hough **候補**については
正しいが、候補から遠い空白画素にまで適用したのが行き過ぎだった。

修正は小さく、Method C 側 STATUS.md の「次にやる候補」最上段に置いた:
全候補線分を膨張させ、その外側を 0 とし、LOTO を再実行して AUC が 0.5 から
動くか見る。動かなければ壁はデータ量（学習に使えるのは 3 タイル）。

方向ヘッドは binary を悪化も改善もさせず、少なくとも併設して安全なことは
確認できた。`extract_segments.py` は動作する（学習済みで方向一致度 0.950、
未学習 0.837）が、マスクが画像の大半を覆う現状では連結成分が融合して
2,890 px の「線分」が出るなど、出力は物理的に無意味。

作業はすべてディスクに保存済みだが **git には未コミット**。2 リポジトリに
レビュー待ちの変更がある。対象ファイルは 01:05 / 02:10 のエントリに加え、
ML 側の `src/extract_segments.py`, `src/dump_segments.py`,
`src/eval_segments.py`, `src/model_defaults.py`, `scripts/loto_job.sh`,
`README.md`, `STATUS.md`、fullscan 側の `analysis-note.md`, `STATUS.md`。

## 2026-07-28 05:25 JST — Claude (kekcc): 背景負例の修正を実装、LOTO 再実行中

05:00 に特定した原因への対策を実装。`real_label_dataset.py` が全 Hough
候補を 12px 幅で描き、その外側の画素を junk としてサンプリングする
(`_sample_background`、明示ラベル 1 画素あたり背景 2 画素、seed 固定)。
1 タイルのラベル被覆率は約 0.95% → 約 2.9% になった。

スモークテスト（8 epoch、検証タイル V00000011）で意図した変化を確認:

| | 飛跡と判定した面積 | 確率中央値 | 確率最小 | val_recall |
|---|---|---|---|---|
| 修正前 | スライスの 78.6% | 0.563 | 0.340 | 約99% |
| 修正後 | **14.3%** | **0.072** | **0.000** | 65〜70% |

ほぼ全部を飛跡と答える状態から、背景を明確に棄却するようになった。
val_loss も約 0.60 → 約 0.37 に改善。

同じ 24 通りの LOTO を LSF 配列ジョブ 55017237（queue h）で再実行中。
比較のため旧結果は `results/loto_nobg/` と `logs/loto_nobg/` に保存、
新しい結果は `results/loto/` と `logs/loto/` へ。旧 npz は
`data/real_labels_nobg/` に残した。完了後にセグメント単位評価を行う。

## 2026-07-28 07:40 JST — Claude (kekcc): 完了 — 背景修正は効いたが十分ではない（AUC 0.54 → 0.59）

LSF 配列ジョブ 55017237 完了。セグメント単位 LOTO、4 fold × 3 seed、
n=1536、基準率 43.6%:

| arm | precision | recall | 予測陽性率 | AUC | 修正前 |
|---|---|---|---|---|---|
| binary | 49.5% [46.0, 53.1] | 55.8% | 49.0% | 0.582 | 0.549 |
| orient | 48.6% [45.3, 52.0] | 61.0% | 54.6% | 0.597 | 0.539 |

**改善した点**: precision が基準率を有意に上回った（両 arm とも CI 下限が
43.6% を超える）。修正前は precision＝基準率ちょうどだった。予測陽性率は
97.7% → 49.0%、スライス上で飛跡と判定する面積は 78.6% → 14.3%、確率の
最小値も 0.340 → 0.000 になり、背景を明確に棄却するようになった。

**足りない点**: AUC 0.59 は偶然よりましというだけ。**層内では基準率との差が
有意でない**（上位100位帯 73.9% vs 基準率 70.4%、CI 下限 69.5）。よって
全体 AUC の一部は「上位帯と裾帯を見分けているだけ」の可能性が高い。
**主指標は層内 AUC にすること。**

方向 arm が binary をわずかに上回った（全体 0.597 vs 0.582、上位帯
0.593 vs 0.550）。CI 内なので断定はできないが、修正前のように区別
不能ではなくなり、害も無い。

`extract_segments.py` も改善: 線分 680 本（旧 144）、中央長 27.9px
（旧 15.8）、最大の融合成分 1,246px（旧 2,890）。ただし 680 本中 355 本が
交差/塊フラグ付きで、連結成分ベースの分割は依然弱い。方向場を使った
分割が次の自然な手。

残る壁はデータ量。学習に使えるのは 3 タイルだけで、過学習も未解消
（train_loss 0.026 vs val_loss 0.98）。次の一手は Method C 側 STATUS.md
の最上段＝ラベル追加で、E07 specials の反応点から放射する飛跡が
非循環な供給源になる。

git には未コミット。両リポジトリにレビュー待ちの変更あり。背景なしの
旧結果は `results/loto_nobg/`、`logs/loto_nobg/`、`data/real_labels_nobg/`
に保存。

## 2026-07-28 09:00 JST — Claude (kekcc): specials を新しいラベル源に、LOTO 実行中

最優先の次手（ラベル追加）に着手。人手クリックを増やすのではなく、
E07 specials の既知反応点を使う。

**手法**: 線分の直線が確認済み反応点から 10px 以内を通り、かつ近い方の
端点が反応点から 150px 以内にあるなら、その線分はその事象の本物の飛跡で
ある可能性が高い。判断の根拠は幾何と物理的に確認された反応点であって、
人間が Hough 出力を採点した結果ではない——よって疑似ラベルと違い、
Method A 分類器の意見を CNN に還流させる循環にならない。線分を提案するのは
依然 Hough だが、本物かを決める主体が変わる。

**純度は仮定せず実測する。** 同じ条件を 1 事象あたり 12 個のランダム点でも
評価し、真の反応点が対照中央値の 3 倍以上を選ぶ事象だけ採用:

| 事象 | 候補 | 選択 | 対照中央値 | 比 | |
|---|---|---|---|---|---|
| D005 | 4569 | 42 | 6.0 | 7.0倍 | 採用 |
| D013 | 3340 | 27 | 3.5 | 7.7倍 | 採用 |
| IBUKI | 8074 | 32 | 16.0 | 2.0倍 | **除外** |
| IRRAWADY | 8510 | 45 | 12.5 | 3.6倍 | 採用 |
| MINO | 4850 | 40 | 8.0 | 5.0倍 | 採用 |
| T004 | 4066 | 30 | 6.0 | 5.0倍 | 採用 |
| T011 | 2472 | 30 | 1.5 | 20.0倍 | 採用 |

IBUKI は密度が高く、ランダム点でも真の反応点とほぼ同数を選ぶため、
偶然が大半を占めるので除外。6 事象・正例 214 線分、推定純度は事象により
約 70〜95%。

**効果の本体は正例の量（track 画素 2.7 万 vs 既存 13.9 万）ではなく
タイルの多様性**。学習タイルが 3 → 9 になる。現状 train_loss 0.026 に対し
val_loss 0.98 という過学習への対策として効くことを期待する。

新規ファイル: `src/specials_label_dataset.py`。`train_real.py` に
`--specials` を追加。これらのタイルは**学習専用**で検証分割には入れない
（検証は人手判断のまま）。`pos_weight` は specials も数えるよう修正
（4.16 → 3.73）。

入力（読み取りのみ）: `/gpfs/group/had/sks/Users/shuhei/work/specials_x20/
<event>/image.json`、`e07-fullscan/tests/specials_gt.json`。
出力: `e07-binary-segmentation/data/specials_labels/*.npz`（6 件）と
LSF 配列 55277503（`results/loto/`、`logs/loto/`）。背景修正版の結果は
`results/loto_bg/`・`logs/loto_bg/` に、背景なし版は `results/loto_nobg/`
に保存済み。

## 2026-07-28 19:55 JST — Claude (kekcc): 完了 — specials ラベルは帰無（AUC 0.592 → 0.594）

対照実験（各アーム 4 fold × seed 1、20 epoch、n=512、基準率 43.6%）:

| | precision | recall | 予測陽性率 | AUC |
|---|---|---|---|---|
| specials なし | 48.0% [42.7, 53.4] | 70.4% | 63.9% | 0.592 |
| specials あり | 50.0% [43.7, 56.3] | 54.3% | 47.3% | 0.594 |

層別 AUC は上位100位帯 0.555→0.560、裾帯 0.538→0.543。学習タイルを
3→9 に増やしたが**判別力は動かなかった**。precision/recall の変化は
動作点の移動にすぎず、AUC はまさにそれを補正した指標。

**検出力の注意（先に明記）**: n=512（track 223 / junk 289）での AUC の
標準誤差は Hanley-McNeil で 0.025、差の検出限界は **0.070 AUC**。
よってこの実験は「大きな改善が無い」ことを示すのであって「効果ゼロ」
を示すものではない。

なおベースライン（20 epoch・1 seed、AUC 0.592）は本日朝の 50 epoch・
3 seed の結果（0.597）を再現しており、短縮設定でも妥当。

**解釈**: specials は正例しか供給しない。判別すべきは「線状の junk」と
「線状の本物」の区別で、specials は junk の例を一つも足さずに「これは
本物だ」とだけ教える。しかもモデルは背景修正後でも予測陽性率 64% と
track を過剰予測している。足りなかったのは正例ではなく**junk と track
を分ける情報**。タイル多様性が効かなかったことも同じ解釈と整合する。

**方針への影響**: 幾何による安価なラベル生成は正例側で頭打ち。残る
選択肢は (1) junk 側の教師を増やす＝人手レビュー。ただし**古典と ML が
食い違う箇所**を優先すればクリックあたりの情報量を最大化できる。
(2) 別種の信号——スライス間 3D 整合性、grain density。1 スライスの
見た目だけでは原理的に分離しにくい可能性があり、AUC 0.59 の頭打ちは
その示唆かもしれない。

実行はワークサーバの 4 コア枠で行った（8 ラン、約 4.5 時間）。LSF が
スケジュールしなかったため——本ユーザーの fairshare 優先度が全 queue で
0.000（queue l に 400 件超投入した影響）、加えて queue s は CPU 上限
150 分で 9 タイルでは 12 epoch しか入らない。3 seed 版の LSF ジョブは
投入したまま残してあり、動けば統計が増える。

新規・変更: `src/specials_label_dataset.py`、`train_real.py` の
`--specials`、`scripts/run_local_ab.sh`、`scripts/loto_job.sh`。
結果は `results/local_{sp,nosp}/`。git は引き続き未コミット。

## 2026-07-29 12:45 JST — Claude (kekcc): `/label_disagree` を追加、ラベル破壊バグを発見・修正

「足りないのは junk と track を分ける情報」という結論を受け、古典分類器と
CNN の不一致が大きい順に候補を出すブラウザ用キューを追加した。

**作る前に測定**: 本番 Hough パラメータで 4 タイル計 47,498 候補のうち
**30.2%（14,341 件）が真逆の判定**、確率差 0.5 超が 9.3%、0.7 超が 396 件。
UI を作る価値が十分ある厚みだと確認してから実装した。

**実装**: `/label_disagree`（＋ `/label_disagree_segments`）は
`/label_uncertain` のテンプレートを共用（endpoint とラベルをテンプレート
変数化。コピーはしていない）。CNN 確率はファイル経由
（`e07-binary-segmentation/data/cnn_scores.json`）で渡し、Flask に torch を
持ち込まない。生成は `dump_segments.py --all-candidates --hough 35,30,40` →
新規 `score_candidates.py`。

**応答 84 秒 → 0.12 秒**: ラベルに依存しない計算を毎回やり直していた 2 箇所
——タイルごとの Hough ＋ 約 12,000 セグメントの特徴量抽出と、
`build_training_set()` が全ラベルファイルのタイルで Hough を再実行する処理
——をメモ化（`labeling._cached_features`、
`track_classifier.features_for_record`）。初回のみ約 80 秒のキャッシュ構築。
`/label_uncertain` も同じ恩恵を受けた。

**ラベル破壊バグ（発火前に発見・修正）**: `label_decide` は保存時に
レコードの Hough パラメータを**現在のサーバ既定値で上書き**する。既定値は
2026-07-23 に 35/30/40 へ変更されたが、既存 512 判定はすべて 8/10/20 で
記録され 2026-07-18 以降未更新。決定は候補リストへの添字なので、
**新規に 1 クリック保存すれば 512 判定が全て別の候補集合（24,038 本 vs
12,003 本、順序も独立）を指すよう静かに書き換わる**ところだった。
7/23 以降クリックが無かったため実害はゼロ。対策としてパラメータごとに
ファイルを分けた（一致すれば追記、異なれば `..._z29__t35l30g40.json`）。
実機検証済み: 新規判定は別ファイルに入り、既存ファイルの md5 は不変、
512 判定は無傷。`real_label_dataset.py` は各ファイルのパラメータを読む
設計なので両方とも正しく使える。

**次にラベルする人への注意**: 新規判定は 35/30/40 の候補母集団に貯まり、
既存 512（8/10/20）とは**別母集団**。単純に合計して数えないこと。

変更: 当リポジトリの `module/server/labeling.py`、
`module/track_classifier.py`、`README.md`、`STATUS.md`、
`analysis-note.md`。ML 側は `src/score_candidates.py` 新規、
`src/dump_segments.py` に `--all-candidates` / `--hough` 追加。
fast tests 52 passed。レビュー起動は
`python -m module.server.app --port 8123`。git は未コミット。

## 2026-09-07 — Phase 1-2 着手: `integrate_smallregions` + `pixellist2poly` の移植

**入力（読むだけ）**: `e07/matlab/{integrate_smallregions,pixellist2poly,
isaline3,isaline3a,mindistance_to_polyline,mindistance_tolineseg}.m`、
`e07/matlab/work1.mat`（`x` 41,609点 / `lseg` 1,239線分 / `polylines` 149本）。

**出力（新規・当リポジトリ所有）**: `module/graphdet/polyfit.py`、
`module/graphdet/integrate.py`、`scripts/check_polylines_reference.py`。
`module/graphdet/geom.py` と `__init__.py`、`tests/test_graphdet.py` に追記。

**検証方法**: `work1.mat` の `lseg`（MATLAB 出力）を入力に与えて
`polylines` 149本と照合する。Phase 1-1 と同じく MATLAB 実行は不要。

**移植方針**: Phase 1-1 と同じく、驚くべき MATLAB 挙動（NaN 比較、
first-of-equals な min、round の half-away-from-zero、列優先の find 順）は
そのまま再現しコメントで明示する。定数の再調整は Phase 2 で行う。

**結果（同日）**: 完了。`work1.mat` の `lseg` を入力に polylines を
**149本ちょうど**返し、全長 118,270 px（参照 118,033、差 0.2%）、
全折れ線が参照から 16 px 以内。生 hit からは 24.5 秒/view
（段1 14.0 + 段2 10.5）。fast tests 63 passed、slow 2 passed。

**Phase 1-1 と違い、ビット一致は達成できない**（できないと確認した）。
`resamplingpoly` の hit 選択 `ell>=0` は、折れ線の端の頂点が定義上
その折れ線の一番外の hit の射影であるため厳密に境界に乗る。実測で
**175 chain すべてが始点・終点に `|ell|<1e-8` の hit を1個ずつ持つ**。
MATLAB と NumPy の BLAS の最終 bit の違いで採否が裏返り、端点が約1px
動く。`np.linalg.norm`→`dnrm2` の差し替えでは 97→99 本しか改善せず、
単一の式の違いではないと確認した。方針は「境界 hit は常に含める」
（`_ELL_SLACK_PX = 1e-9`）。逐語版は 150本・最悪 76 px、「常に除く」は
hit ゼロの折れ線が出て例外。採用版は本数が参照と一致し最悪 16 px。

**評価尺度も変えた**: 頂点リスト一致ではなく、1px 再サンプリング後の
曲線 Hausdorff 距離。曲がり角の頂点が hit 数個ずれただけで不一致に
なるのを避けるため。

**MATLAB 側の不具合3件**（analysis-note.md 2026-09-07 に詳述）:
`kousinflag`/`koushinflag` の綴り違い、最終行の要素数不一致で落ちうる
代入、flag=2/3 分岐が全点間距離行列で view 規模に載らないこと。

変更: `module/graphdet/{integrate,polyfit,geom,__init__}.py`、
`scripts/check_polylines_reference.py`、`tests/test_graphdet.py`、
`README.md`、`STATUS.md`、`analysis-note.md`。git は未コミット。

## 2026-09-07 — Phase 1-3: `detectbunki` 移植 + efficiency/purity の初測定

**入力（読むだけ）**: `e07/matlab/detectbunki.m`、`e07/matlab/simdata8.mat`
（`Summary` 10事象分、`dspl` 間引き hit）。
**出力（新規・当リポジトリ所有）**: `module/graphdet/branch.py`、
`scripts/eval_branches.py`。`__init__.py`・`tests/test_graphdet.py`・
`README.md`・`STATUS.md`・`analysis-note.md` を更新。

**結果**: 移植3段が揃った。10事象の真の分岐点 130 個に対し、
一致半径 25 px で **efficiency 96.2% / purity 74.0%**（10 px なら
93.1% / 55.3%）。**efficiency は十分、弱点は purity**（真 130 に対し
215 個を出す）。一致した 125 個のうち 4 個は別の真の分岐点と同じ
再構成頂点に潰れており、分解能はこの数字ほど良くない。

**移植上の判断2件**:
- MATLAB の `linkage`+`cluster`(cutoff 0.5) は 0/1 距離・single linkage
  なので**連結成分そのもの**。密な M×M 距離行列をやめて BFS にした。
- `branch_points()` は**移植ではなく追加**。`detectbunki` はグループしか
  返さないが E07 が要るのは座標なので、グループ化が既に使っている
  共有 hit の重心から導出した。

**MATLAB のバグをもう1件**: 退化した長さ0の線分に対し `v./norm(v)` が
NaN を作り、`min` が NaN を飛ばすことで通常は無害だが、**候補が全部
NaN のとき `min` は NaN と添字1を返し `~isinf(NaN)` が真なので誤接続
する**。移植側は退化線分を inf として明示的に弾いた。事象1（参照照合に
使う事象）には長さ0の線分が無いので、段2の照合結果は不変。

**測定時の注意**: 事象6〜10 の所要が事象1〜5 の約5倍だが、これはデータ
ではなく**ワークサーバの4コア制限**（3段すべてが同じ比率で遅くなって
いる）。素の値は 24.5 秒/view。

fast tests 68 passed。git は未コミット。

## 2026-09-07 — Phase 2: エクスポート格子の較正。30 px は粗すぎると実測

**入力（読むだけ）**: `e07/matlab/{mabiki.m,simdata8.mat}`。
**出力（新規・当リポジトリ所有）**: `module/graphdet/{config,downsample,
simeval}.py`、`scripts/scan_sampling.py`。`module/graphdet/{geom,detectlseg,
integrate,branch,__init__}.py`、`module/matlab_export.py`、
`tests/test_graphdet.py`、`README.md`、`STATUS.md`、`analysis-note.md` を更新。

**結論**: `matlab_export` の `_GRID_CELL_PX = 30` は**分岐点 purity を
78.8% → 17.5% に落とす**。同じシミュレーションを別ブロックで間引き直して
測った（真値は `Summary` 由来なので間引きに影響されない）。膝は **6 px**。
30 px は 2026-07-11 に MATLAB を 2.5時間/tile に収めるため選ばれたもので、
移植で約250倍速くなった今その制約は無い。
→ `_GRAPH_CELL_PX = 6` を新設し export/CLI の既定に。ノイズフィルタと
viewer overlay は 30 px でチューニング済みなので `noise_cell` で分離。

**段の切り分け**: 段1・段2 は 30 px でも無傷（軌跡長 98%、真の頂点 14/14 の
近くに折れ線の頂点がある）。**壊れるのは段3だけ**で、`detectbunki` が
「1.5 px 以内で共有された hit」で判定するため、定数では直らない。
幾何判定（端点近接）の代案も試作したが purity 26% 止まりで**不採用**。

**足場**: `DetectorConfig` に全距離定数を集約。**透過方向の許容値と
長さスケールを分離**したのが要点で、`for_spacing()` は後者だけを直す。
既定は MATLAB 値のままなので参照照合は不変（段1 1,239本 全一致・
最大 2.5e-13 px、段2 149本、段3 eff 92.9%/purity 92.3%）。
`mabiki.m` も移植し `dspl` と完全一致を確認。

**未測定のリスク**: 6 px の実 E07 データでのコスト。シミュレーションは
159本/view だが実 E07 はもっと密。**本番エクスポート前に 1 tile で実測**。
また `z_scale` はまだ MATLAB 値のまま（`E07_Z_SCALE` は定義済み）。

**測定時の注意**: ワークサーバの4コア制限で、掃引の後半は前半の3〜5倍の
時間がかかっている。時間の絶対値は信用しないこと。

fast tests 22 passed（graphdet）、slow 2 passed。git は未コミット。

## 2026-09-08 — グラフ検出器を実 E07 タイルで走らせた + Method A の LSF 制約を撤回

**入力（読むだけ）**: 実 E07 タイル
`.../IMAGE00_AREA00/V00000000_L0_VX0000_VY0000_0_058.{json,spng}`、
`e07/matlab/simdata8.mat`。
**出力（作業ファイル、`~/private/tmp/` に置いた。リポジトリ外）**:
`e07_pl_cell{6,30}.npy`、`e07_seg_cell30.npy`、`e07_poly_cell30.npy`、
`memtest.parquet`、`mg5.parquet`、`vtx_*.parquet`。
**変更（当リポジトリ所有）**: `module/graphdet/{detectlseg,integrate,
branch,geom,config}.py`、`config/kekcc.yaml`、`scripts/kekcc_job.sh`、
`tests/test_graphdet.py`、`README.md`、`STATUS.md`、`analysis-note.md`。

**結果1: 実タイルで end-to-end が通った（約45分/view）。** そこまでに
**厳密な最適化3件**（参照照合は完全に不変）:
① `refine_endpoints` は動いた1本の列だけ再計算（N=800 の region で
176.9→4.23 秒、指数 2.6→1.6）、② 段2 の端点探索を k-d tree に、
③ `_resample`/`attachment_codes` の全 hit 走査を近傍クエリに。
さらに段3 は密行列 7 GB・M² =8.4億ペアだったので疎行列＋junction hit
走査に変えた。

**結果2: `for_spacing()` の分類が間違っていた。** 全部スケールすると
端点探索箱が 50→500 px になり実タイルの段2 が60分超で終わらない。
シミュレーションで測ると block 6 で 90.2/66.0（全部）vs 87.8/**75.5**
（間隔のみ）vs 85.4/75.9（なし）。弱いのは purity なので**間隔のみ**が
正しい。実タイル段2 は 60分超 → **154 秒**。

**結果3: 壁は格子ではなく密度。** 実 E07 は cell=30 でも折れ線が
28,988本（シミュレーション 149本の約200倍）、branch point 8,118個
（同13個）。cell=6 は 1 region 25分超で非現実的。次は**エクスポート
段階の密度削減**か **`REGION_PX` を下げて 1 region 約163点に保つ**か。

**結果4: Method A は LSF に投げられる（7月の結論を撤回）。**
`config/kekcc.yaml`/`scripts/kekcc_job.sh` に致命的バグ3件（input パスの
`E07/` 欠落、存在しない `module.analyze` の呼び出し、`n_jobs: 135` の
メモリ超過）。実測 1 view **1.55 GB** / 2分。7月の「6.75 GB」は
4 view 相当だった。→ `n_jobs: 2025`、出力先 `results/fullscan_v7`。
**未投入**（投入は明示依頼待ち）。

**結果5: mg=40 の④への影響を測った**（全域再解析の前提条件）。
実 view 1枚で候補 193→2,533（13.1倍）。ただし **mg=5 では n≥8 の
候補がゼロ、mg=40 では66個**。高多重度の星が原理的に見えていなかった。

fast tests 22 passed（graphdet）。commits: 1717a10 / 35e52a7 / b2e79fe /
dd393d1 / それ以降。

**追記（同日 22:00）: 密度の壁は越えた。** 上の「cell=6 は非現実的」は撤回。
① エクスポートの `denoise_method` を分類器モードに（既存512ラベルで学習、
人手追加なし）→ cell=6 の hits 1,667,324 → **784,522**（2.1倍減）。
`threshold` モードは legacy より甘く10倍遅いので使う理由が無い。
② `_merge_overlapping` を全セグメント同時計算に（`refine_endpoints` を
直した後は段1の85%）→ N=3,013 で 331.8 → **39.0 秒**。
結果 **cell=6 が約2.77時間/view**（合計 約3時間/view、段1 メモリ 0.3 GB）。
シミュレーションでの purity は cell=30 の 17.5% に対し **75.9%**。
参照照合は不変（段1 1,239本 全一致 2.5e-13 px）。
**cell=6 の end-to-end は未実施**——LSF queue `h` 向き。commit e763a36。

## 2026-09-09 — Method A 全域再解析: パイロット20 view を投入

**入力（読むだけ）**: `/gpfs/group/had/sks/E07/tohoku/fullscan/E07/MOD108/
PL12/tohoku-v1/AREA00/IMAGE00_AREA00`（2025 view）。
**出力（当セッション所有・新規）**: `results/fullscan_v7/chunk_0001..0020.parquet`、
`logs/kekcc/job_{1..20}.{log,err}`、`logs/kekcc/analyze_00{01..20}.log`。
**変更（当リポジトリ所有）**: `module/pipeline/lsf_queue.py`（新規）、
`module/pipeline/cli_submit_kekcc.py`、`config/kekcc.yaml`。

**キューは投入時に自動選択する**（`queue: auto`）。KEKCC のキュー混雑は
時間単位で変わる——2026-09-08 夜は `h` が PEND 0 だったが、翌 2026-09-09 には
PEND 2,820 になっていた。`bqueues -u <user>` で投入可能なキューだけを取り、
CPU/wall/メモリ制限で足切りし、「いま起動できるジョブ数」（ユーザ slot 上限と
空き slot の小さい方 ÷ n_cores）と待ち行列の短さで順位付けする。
今回の選択は **`p`**（startable 120、PEND 0）。

**まずパイロット20 view**（`--array 1-20`。`--chunk-total` は 2025 のままなので
本番と同じ分割の実スライスで、出力は捨てにならない）。確認したら残りを投げる。

`results/` の 2026-05-14 産物（mg=5）とは出力先を分けてある。

**パイロット結果（2026-09-09 00:35、job 94622705、queue `p`）: 20/20 成功。**
CPU 125〜134 秒/job（ワークサーバの 277 秒より速い＝throttle が無いため）、
**MAX MEM 1.2 GB**（4 GB 制限に対し十分）、出力 13.4〜14.3 MB/view。
投入 00:32 → 全完了 00:35。`chunk_0001` は手元で回した view 0 と
**634,577 tracks で完全一致**。stderr は空
（`logs/kekcc/job_*.err` に見えたエラーは 2026-05-09 の残骸だったので
`logs/kekcc/archive_2026-05/` へ退避した）。
→ 残り 2,005 view（`--array 21-2025`）を投入する。
全域の見込み: CPU 約73時間、出力 約28 GB、queue `p` の同時120本で約40分。

**トラックカタログ完成（2026-09-09 01:40）**: 2,025 chunk、欠番ゼロ・空ゼロ、
**1,244,606,615 tracks**（min 366,806 / median 617,823 / max 665,501 per view）、
**26 GB**、`results/fullscan_v7/`。投入から完了まで**約1時間**（queue `p`、
同時120本、配列は1000要素上限のため3分割）。旧 mg=5 カタログ（約11,842本/view）
の**52倍**。

**次に④（反応点探索）を投入する。** 出力先 `results/vertex_v7/`
（`vertex_NNNN.parquet`）、ログ `logs/kekcc/vertex_*.{log,err}`。
`scripts/kekcc_vertex.sh` にも同種の腐りがあった——存在しない
`scripts/find_vertices.py` を呼んでいたので `module.pipeline.cli_find_vertices`
に修正し、conda 無しノードのフォールバックと上書き拒否も入れた。
`cli_submit_vertex_kekcc.py` も自動キュー選択・配列分割・`--array` に対応させ、
既定メモリを 8000（4 GB 制限超）→ 4000 に修正。
実測 1 chunk あたり **22 秒・705 MB**、候補 7,902 個/view。

**全域完走（2026-09-09 01:43）**:
③ `results/fullscan_v7/` = **1,244,606,615 tracks**（2,025 chunk、欠番・空ゼロ、26 GB）、
④ `results/vertex_v7/vertex_*.parquet` = **16,728,649 候補**（572 MB）、
`vertices.parquet`（マージ、464 MB）、
`vertices_merged.parquet` = **1,516,569 反応点**（`--min-slices 2
--min-tracks 8`、62 MB）。**投入から全カタログ完成まで約1.5時間。**
ΛΛ ペア探索（`module/pipeline/pairs.py`）は 2026-05-14 に廃止済みなので
現行パイプラインはここで終端。
**1.52M という数はそのまま④の precision 問題**であり、物理ベース
フィルタ（PID、頂点運動学）が必須であることの再確認になった。
旧 `results/`（2026-05-14、mg=5）は残置。

## 2026-09-09 — 既知 vertex の「順位」測定（recall ではなく precision を測る）

**入力（読むだけ）**: `specials_x20/<event>/image.json`（9事象、うち7つが E07）、
`tests/specials_gt.json`（2026-05-12 のクリック済み真値、200px XY / 30µm Z）。
**出力（新規・当リポジトリ所有）**: `scripts/rank_specials.py`、
`results/rank_specials.json`。

**なぜ**: これまでの specials 測定は「見つかるか」だけを見ており
（`test_specials.py` 35/35 通過）、それは recall であって問題ではなかった。
全域カタログが 1,516,569 候補になった今、**真の vertex が候補リストの
何位に来るか**が唯一意味のある指標である。真値は5月にクリック済みなので
**人手ラベルは不要**。

production カット（`results/vertex_v7` を作ったもの）と relaxed カット
（beam-angle と angle-spread を外したもの）の両方を出す。前者は運用上の
数字、後者との差で「カットが捨てたのか、順位に埋もれたのか」を分離できる。

**B' 側も同じ既知 vertex で測る（2026-09-09）**:
**入力（読むだけ）**: `specials_x20/<event>/image.json` 9事象、
`tests/specials_gt.json`、`results/manual_labels`（分類器の学習に既存512ラベル）。
**出力（新規・当セッション所有）**: `results/graphdet_specials/<event>.json`、
`logs/kekcc/graphdet_*.{log,err}`。
**変更**: `scripts/graphdet_specials.py`（新規）、
`scripts/kekcc_graphdet_specials.sh`（新規）、`module/matlab_export.py`
（`z_range` 引数を追加）。

**z 窓が要る**: specials は最大200スライスだが graphdet の小領域は
`REGION_Z = 80` で、それを超える hit は**黙って捨てられる**。真の vertex の
スライスを中心に80スライス窓を取る。古典側の比較も同じ窓で行う必要がある。
設定は 2026-09-08 の測定で決めた **cell=6 + 分類器デノイズ**。
まず IBUKI（60スライスで最小）1事象をパイロットとして投げる。

## 2026-10-23 15:10 JST — Claude (e07-srv): 作業意図 — specials 照合の z 判定修正、e07-srv への移行

**背景**: ユーザーが GPU 機 e07-srv（Ryzen 9 9900X / 122 GB / RTX 5070 Ti）
を購入し、④（反応点）まで kekcc ではなくここで行う方針。tohoku-v1 全
2,025 view（307 GB）はローカルにある。kekcc の未 push 3 コミット
（`ecd9570`〜`85678b5`）をローカル main に fast-forward で取り込み、
`results/` の小さい成果物（`graphdet_specials/`、`rank_specials.json`、
`specials_merged/`、`vertex_crops_v6*_labels.csv`、`vertex_v7/`）を
kekcc からコピーした（kekcc 側は無変更）。

**見つけた不具合（Codex の指摘を実データで確認）**: specials の z 判定が
実質無効。画像 JSON の z はステージ座標 mm（刻み 0.0030）で、
`z_mean` も mm。一方 `tests/specials_gt.json` の `z_um` は mm 値を
0.1 mm 単位に丸めたもので、`tolerance_z_um = 30` と直接比べているため
「30 mm 以内」＝無制限になっている。`rank_specials.py` と
`tests/test_specials.py` が該当。

**変更**: 真値の z をクリックしたスライス番号 `z_slice` から
`reader.z_positions()` で引き、許容値を mm に換算（30 µm = 0.030 mm）
して比較する。物理的な z 刻み（ステージ 3.0 µm か乳剤中 1.5 µm か）は
ユーザーに確認中なので、ここではステージ座標どうしの比較に留める。
**所有ファイル**: `scripts/rank_specials.py`、`tests/test_specials.py`、
`tests/specials_gt.json`（コメントのみ）、出力 `results/rank_specials.json`。
**ジョブ**: e07-srv で `rank_specials.py` を再実行（数分）。

## 2026-10-23 15:34 JST — Claude (e07-srv): 追記 — `rank_features.py` も所有、z 判定は「z 範囲に含む」へ

Codex 指摘により `scripts/rank_features.py` も修正対象に追加（所有）。
同スクリプトは 200 px 内の候補から **n_tracks_max 最大のものを真値に
選んでから**各特徴量の順位を測っており、n_tracks_max に有利だった。
真値は「XY 最近傍」で特徴量と独立に決め、同順位は範囲で、全一致候補の
最良順位（全特徴量に等しく甘い）も併記する。

z 判定は `z_mean` ではなく「クリック深さが候補の `z_min`〜`z_max`
（±30 µm）に入るか」に統一（3 ファイル）。星の飛跡は vertex から z の
片側へ出るので交点はその側のスライスにしか出ず、`z_mean` は span の
半分ほどずれる。`z_mean` ±30 µm では IBUKI が 95 位になるが、これは
判定側の偏り。結果は analysis-note に記録する。

## 2026-10-23 15:45 JST — Claude (e07-srv): 作業意図 — v7 反応点候補の層別無作為監査の準備（判定はまだ）

Codex 提案（2026-10-23 相談）に沿って、④の precision を測る監査の
**標本と判定画面を用意する**。判定作業（人手）を始めるかはユーザー判断。
**入力（読むだけ）**: `results/vertex_v7/vertices_merged.parquet`
（kekcc からコピー）、`fullscan-image/` の生画像。
**層**: 各 view 内で `n_tracks_max` 上位20 と `angle_spread_best ×
n_slices` 上位20（同順位は含める）の 2 つの集合から、排他的な 4 層
（両方 / n_tracks のみ / sp×nsl のみ / どちらでもない）を作り、各100件を
無作為抽出（seed 固定、抽出確率を保存）。
**出力（新規・所有）**: `scripts/vertex_audit.py`（sample / render）、
`results/vertex_audit_v7/`（`key.csv` = 層と順位、`blind.csv` = 判定用、
`crops/` = z 方向に並べたスライスのモンタージュ PNG）。
**変更（所有）**: `module/pipeline/cli_review_crops.py` に
`--categories` を追加（既定は従来の good/bad/unclear のまま。監査は
vertex/crossing/junk/unclear）。README、pipeline.md は変更があれば更新。

## 2026-10-23 16:10 JST — Claude (e07-srv): 追記 — 監査を Codex レビューで修正、予備監査 40 件、GPU 方針

`scripts/vertex_audit.py` を Codex レビューで修正（z 範囲の余白の向き、
端の候補のマーカー位置、key 上書き・古い PNG 再利用の防止、同順位を
乱数で崩して両ランキングの予算を揃える、全スライス出力）。
`cli_review_crops.py` に**スライス送り**（`/slices/<name>`、W/S、P）と
`/crop/` のパス逸脱防止を追加。各層10件の予備監査 40 件を描画済み
（`results/vertex_audit_v7/crops/`）。判定は未着手。

**ユーザー方針（2026-10-23）**: kekcc の使用は今後もありうるが、
**なるべく GPU（e07-srv）を使った実装に切り替える**。B' 段1 の高速化は
CPU 並列/LSF ではなく GPU 移植を第一に設計し、CPU 経路も残す。

## 2026-10-23 16:19 JST — Claude (e07-srv): 作業意図 — graphdet 段1 の高速化（`_merge_overlapping` の差分更新、その後 GPU）

e07-srv で V00000991（cell=6＋分類器、754,765 hit、領域あたり中央値
2,972 hit）の段1 を計測。最密領域（5,464 hit）で grow 75 s のうち
`_merge_overlapping` が 73 s。1 回の統合ごとに重なり行列 EᵀE を全再計算
しているが、変わるのは 2 列だけなので**差分更新**にする（整数のまま
なので結果は不変、参照照合で確認）。その後、端点調整の候補評価
（`membership_from_segments` を候補シフトについて一括）を torch で GPU 化
し、CPU 経路を残す。
**所有ファイル**: `module/graphdet/detectlseg.py`、（GPU 化時）
`module/graphdet/geom.py`、`tests/test_graphdet.py`。
**ジョブ**: e07-srv 上の計測のみ（出力は scratch）。

## 2026-10-23 16:44 JST — Claude (e07-srv): 作業意図 — `_footprint_width` の一括化と GPU 化（エクスポート高速化）

段1 の差分更新・候補一括・近傍限定で、最密領域は 94 s → 約 14 s
（出力はビット一致、MATLAB 参照テスト通過）。次の律速はエクスポート:
V00000991 で 540 s/view、1 スライス 16.5 s のうち 13 s が
`finder._footprint_width`（線分ごとの Python ループ、1 スライス約 2.3 万
線分）。全線分を一括で計算する `footprint_widths(tracks, binary,
device=None)` を追加し、torch（CUDA）があれば GPU、無ければ numpy。
座標は np.linspace/np.round と同じ演算順の float64 なので結果は不変。
**所有ファイル**: `module/pipeline/finder.py`、`module/track_classifier.py`、
テストを追加する場合 `tests/` の新規ファイル。

## 2026-10-23 17:45 JST — Claude (e07-srv): 完了 — 段1・エクスポートの高速化（ビット一致）

段1: `_merge_overlapping` の差分管理（行最大・行数・共有数）、端点候補の
一括＋外接箱内評価、thin SVD（`geom.right_vectors`）、
`detect_lseg_view(workers=N)`。エクスポート: `finder.footprint_widths`
（GPU）、`_measure_tracks` の GPU 候補抽出。新規 `module/device.py`
（`E07_DEVICE`）。V00000991 で段1 106 s（12 並列）、エクスポート約100 s。
出力は旧版とビット一致、`tests/test_graphdet.py`（slow 含む）通過、
手法 A の `find_tracks` も CPU/GPU 一致。詳細は analysis-note。

## 2026-10-23 17:49 JST — Claude (e07-srv): 作業意図 — e07-g4-hypernuclei の疑似画像で手法 A を確認

e07-g4-hypernuclei（別セッション）が作った疑似顕微鏡画像 5 事象×2 版
（物理 z 刻み 3.0 / 1.5 µm）を SpngReader で読み、`rank_specials.py` と
同じ手法 A（本番カット＋relaxed）を流して候補 CSV を作る。
**入力（読むだけ）**: `~/work/e07-g4-hypernuclei/data/images/nagara5_dz{3.0,1.5}/`。
**出力（新規）**: `results/sim_eval/nagara5_dz*_methodA_{production,relaxed}.csv`。
スクリプトは scratch（リポジトリ変更なし）。

## 2026-10-23 18:02 JST — Claude (e07-srv): 作業意図 — B' specials を固定設定・同じ z 判定で取り直す

kekcc の `results/graphdet_specials/` は事象ごとに cell（6/8/10/16）と
z 窓が違い、照合も XY のみ（Codex 指摘）。`scripts/graphdet_specials.py` に
`--cell`（固定、自動拡大しない）と `--workers` を追加し、branch point の
z を窓オフセットと 1 始まり添字からステージ mm に戻して、XY 200 px かつ
クリック深さ ±30 µm で照合する。e07-srv で cell=6 固定、9 事象。
**所有ファイル**: `scripts/graphdet_specials.py`。
**出力（新規）**: `results/graphdet_specials_e07srv/`（kekcc の結果は残す）。

## 2026-10-23 18:14 JST — Claude (e07-srv): 進捗 — 監査の引き渡し準備、疑似画像での手法 A

監査（Codex 指摘を反映）: 候補内で共通の濃度尺度、`render_info.csv`、
判定ごとの時刻・Note・秒数（従来 ts が空だった不具合も解消）、
`vertex_audit.py recheck`（20% を別 id で再判定）、判定手引き
`results/vertex_audit_v7/INSTRUCTIONS_ja.md`。specials 真値位置と画像端で
表示の回帰確認済み（十字が D005 の星の頂点に乗る）。
疑似画像（e07-g4-hypernuclei）: dz=1.5 で捕獲点を多く検出、dz=3.0 は
ほぼ不検出、候補数は実データ（~750/view）よりはるかに少ない。実画像と
の統計差（前景率 8.6% 対 1.3% など）を相手セッションに送付し、効率推定
は写実性を合わせてからとした。

## 2026-10-23 19:32 JST — Claude (e07-srv): 作業意図 — 疑似画像 v3 で手法 A と B'

e07-g4-hypernuclei の校正後モデル v3（実 view への埋め込み版＝本命、
完全疑似版）5 事象×2 版で手法 A、埋め込み版で B'（cell=6＋分類器、
12 並列）。出力 `results/sim_eval/v3_*_{methodA_*,bprime}.csv`。
スクリプトは scratch。B' specials 再取得は D005 まで実行中。

## 2026-10-23 20:29 JST — Claude (e07-srv): 変更 — `merge_vertex_slices` に `z_best` 列

e07-g4-hypernuclei の疑似画像（正解付き）で、手法 A の候補は XY が数 µm
と正確なのに、z 範囲の端は反応点の深さに偶然以上に近くないと分かった。
最多飛跡のスライス（マージの種）の z を `z_best` として出力に追加
（既存列は不変）。**所有ファイル**: `module/pipeline/vertex.py`、
`pipeline.md`。100 事象の手法 A は新しい列込みで流し直す。

## 2026-10-23 21:45 JST — Claude (e07-srv): 進捗 — 疑似画像 100 事象の評価、B' specials 完了

e07-g4-hypernuclei と照合仕様をすり合わせ（edge / inclusive / best、一対一、
乱数ずらし対照）、v3 埋め込み 100 事象×2 版で手法 A を評価。B' specials
9 事象の取り直し完了。詳細は analysis-note。手法 A の残り（ll11be、ibuki、
replay）と B'（v3 dz1.5、replay）は実行中。

## 2026-10-23 22:19 JST — Claude (e07-srv): 作業意図 — 埋め込み前の実 view で手法 A（背景対照）

e07-g4-hypernuclei の依頼。v3 埋め込みの元 view 98 枚（`background_views_v3_embed_nagara_dz3.0.csv`）で、疑似画像と同じ設定（rank_specials と同じカット、min_slices=1、z_best 入り）の手法 A を流す。出力 `results/sim_eval/v3_bgonly_nagara_methodA_{production,relaxed}.csv`。スクリプトは scratch。

## 2026-10-23 23:20 JST — Claude (e07-srv): 完了 — 自律評価を締め、人の判断待ち

手法 A（v3 8 データセット＋背景対照）と B'（nagara5 2 版、replay 各 10 事象）が完了。実行中のジョブなし。次は予備監査 40 件（人）とユーザー判断。

## 2026-10-24 00:25 JST — Claude (e07-srv): 作業意図 — v4 完全疑似版で手法 A、埋め込み版で B' を 20 事象追加

e07-g4-hypernuclei の依頼。(1) v4_synth_nagara5_dz3.0（5 事象）、v4_synth_nagara_replay_dz3.0・v4_synth_ibuki_replay_dz3.0（各 10 事象）で手法 A（production / relaxed、z_best 入り）→ `results/sim_eval/<名前>_methodA_{production,relaxed}.csv`。(2) その後 v3_embed_nagara_dz3.0 の ev0000〜0019 で B'（cell 6、12 並列）→ `results/sim_eval/v3_embed_nagara_dz3.0_bprime.csv`、終了時に `.done`（約 2 時間）。スクリプトは scratch、リポジトリのコード変更なし。

## 2026-10-24 02:35 JST — Claude (e07-srv): 完了 — v4 で手法 A、埋め込み版で B' 20 事象

v4 完全疑似 3 データセットの手法 A が完了（候補は production 約 795 件/view、relaxed 約 900 件。v3 完全疑似は約 40 件、実データは約 770 件）。v3_embed_nagara_dz3.0 ev0000〜0019 の B' も完了（約 2.9 万分岐点/事象、1 事象 250〜880 秒）、`.done` 作成済み。評価は e07-g4-hypernuclei 側。

## 2026-10-24 04:12 JST — Claude (e07-srv): 作業意図 — v11 完全疑似版で手法 A

e07-g4-hypernuclei の依頼。v11_synth_nagara10_dz3.0、v11_synth_nagara_replay_dz3.0、v11_synth_ibuki_replay_dz3.0（各 10 事象）で手法 A（production / relaxed、z_best 入り）→ `results/sim_eval/<名前>_methodA_{production,relaxed}.csv`。scratch のスクリプト、リポジトリのコード変更なし。

## 2026-10-24 04:16 JST — Claude (e07-srv): 完了 — v11 完全疑似版で手法 A

v11 の 3 データセット（各 10 事象）が完了。候補は production 約 905 件/view、relaxed 約 973 件（v4 は約 795 / 900、実データは約 770）。評価は e07-g4-hypernuclei 側。

## 2026-10-24 04:32 JST — Claude (e07-srv): 作業意図 — specials の B' 分岐点を書き出す（暗さ順位付けの確認）

e07-g4-hypernuclei が、疑似画像では B' の分岐点を画像の暗さで並べると手法 A を上回ることを示した。実データの既知事象で確かめるため、`scripts/graphdet_specials.py`（この変更の間は私が担当）に `<event>_points.csv`（vx_px, vy_px, slice, z_mm, mult）の書き出しを足す。specials 9 事象を `--cell 6` で `results/graphdet_specials_e07srv/` に流し直す（1〜2 時間）。JSON の要約は変わらないはず。

## 2026-10-24 05:54 JST — Claude (e07-srv): 完了 — specials の B' 分岐点を書き出した

specials 9 事象を `--cell 6` で流し直した。JSON の要約は 2026-10-23 の実行と同一（秒数以外）。`results/graphdet_specials_e07srv/<事象>_points.csv` に全分岐点（計 22.5 万点）。暗さによる順位付けは e07-g4-hypernuclei に依頼。`scripts/graphdet_specials.py` の担当を解除。

## 2026-10-24 06:05 JST — Claude (e07-srv): 作業意図 — v3_embed_nagara_dz1.5 ev0000〜0019 で B'

specials の順位付け（e07-g4-hypernuclei、output/specials_ranking.md）では、多重度と暗さの組み合わせが実データ 9 事象すべてで対照を上回った。一方、dz3.0 の疑似画像では多重度が効かなかった。dz1.5 の疑似画像が実データと同じ振る舞いをするかを見るため、v3_embed_nagara_dz1.5 ev0000〜0019 で B'（cell 6、12 並列）→ `results/sim_eval/v3_embed_nagara_dz1.5_bprime.csv` と `.done`（約 2 時間）。dz3.0 の実行と同じ 20 事象。scratch のスクリプト、リポジトリのコード変更なし。

## 2026-10-24 06:55 JST — Claude (e07-srv): 作業意図 — v14 完全疑似版（dz1.5）で手法 A

e07-g4-hypernuclei の依頼。v14_synth_nagara_replay_dz1.5、v14_synth_ibuki_replay_dz1.5（各 10 事象）で手法 A（production / relaxed、z_best）→ `results/sim_eval/<名前>_methodA_{production,relaxed}.csv`。dz1.5 の B' と並行。scratch のスクリプト。

## 2026-10-24 06:58 JST — Claude (e07-srv): 完了 — v14 完全疑似版（dz1.5）で手法 A

v14 の 2 データセット（各 10 事象）が完了。候補は production 約 880 件/view、relaxed 約 950 件。dz1.5 の B' は実行中（この時点で 6/20）。

## 2026-10-24 07:52 JST — Claude (e07-srv): 完了 — v3_embed_nagara_dz1.5 ev0000〜0019 で B'

20 事象、約 2.9 万分岐点/事象、`.done` 作成済み。dz3.0 との順位付けの比較は e07-g4-hypernuclei 側。実行中のジョブなし。

## 2026-10-26 14:55 JST — Claude (e07-srv): 作業意図 — 点群の質の評価器（MATLAB 前の segmentation）

ユーザーの指示で方針変更: ハイパー核の反応点は脇に置き、グラフ検出器に渡す点群を作る段（背景のむら落とし、二値化、ゴミ落とし、格子での代表点）を、点群と飛跡の質で比べて開発する。計画は Codex（第 8 回）と合意。新規 `scripts/eval_pointcloud.py`（私の担当）: 段ごとの切り分け（大津のみ／小さな塊の除去まで／ゴミ落とし off・legacy・threshold・classifier／格子幅と細線化）を、e07-g4-hypernuclei の画素ラベル（`labels.npz`）で採点する。半径ごとの点の純度（位置をずらした偶然一致つき）、種類別のラベル領域の被覆率、飛跡ごとの被覆率と新たな欠け、別の飛跡を混ぜた点、重複、グラフ検出器の小領域ごとの点数。今は v14 で作り、本番の比較は v15（dz 4.0、粒子単位の真値を依頼済み）を待つ。本番コードは当面変更なし。出力は `results/pointcloud_eval/`。

注記: 物理刻みは約 4.0 µm/枚に改訂された（e07-g4-hypernuclei、層の厚さの計数）。`module/graphdet/config.py` の MATLAB_Z_SCALE（3.0/0.29）と未使用の E07_Z_SCALE（1.5/0.29、「E07 は 1.5 µm」の注記）が影響を受ける。変更はユーザーの判断に委ねる。

## 2026-10-26 15:28 JST — Claude (e07-srv): 進捗 — 粒子単位の真値での点群評価

`scripts/eval_pointcloud.py` を、e07-g4-hypernuclei の `grains.npz` と 3D で照合する形にした。開発用 2 事象（校正途中の v15、数字は報告に使わない）では、本番の分類器によるゴミ落としは同じ点数の無作為な間引きより悪く、DoG による粒子検出（`dog3d`）は約 6 割の点数で純度・拾い率とも高い（1 view 10 秒）。実 view では DoG の点数は合成と近いが、長い線状の飛跡には点がほとんど付かない。本番の点群作成は変更なし。詳細は analysis-note。

## 2026-10-26 15:38 JST — Claude (e07-srv): 作業意図 — v15 の調整用と埋め込み版で点群の方式を比較

`scripts/eval_pointcloud.py`（新しい方向別の線検出 `ridge` / `ridge3d` / `dogridge` を含む全方式）を、`v15_synth_tune_dz4` と `v15_embed_nagara_dz4`（各 10 事象）で流す → `results/pointcloud_eval/v15/`。仕組みの確認のみで、確定の比較は e07-g4-hypernuclei との合意どおり v16 で行う。埋め込み版では、実背景の中での信号の粒子の拾い率を見る（純度は意味がない）。

## 2026-10-26 17:42 JST — Claude (e07-srv): 作業意図 — single_eval_dz4 で点群の方式を比較

`scripts/eval_pointcloud.py`（otsu, blob, classifier, otsu_rand, dog, dog3d, ridge, dogridge。背景だけの対照つき）を、e07-g4-hypernuclei の `single_eval_dz4`（80 事象 × 単一飛跡 25 本）で流す → `results/pointcloud_eval/single_dz4/`。飛跡ごとの拾い率を `single_tracks.csv`（種類・dip・長さ・dE/dx）と突き合わせる。

## 2026-10-26 19:55 JST — Claude (e07-srv): 作業意図 — v19_embed_nagara_dz4 で手法 A、v19 合成で点群評価

e07-g4-hypernuclei の依頼。`v19_embed_nagara_dz4`（100 事象）で手法 A（production / relaxed、z_best）→ `results/sim_eval/v19_embed_nagara_dz4_methodA_{production,relaxed}.csv`。dz3.6 は後で。B' は dz4 だけ、低い優先度で後回し（約 10 時間）。次に `v19_synth_tune_dz4`（調整用）で点群評価。`v19_synth_eval2_dz4` は方式としきい値を固定するまで触らない。

## 2026-10-26 20:15 JST — Claude (e07-srv): 作業意図 — v19 の埋め込み前の実 view で手法 A（背景対照）

e07-g4-hypernuclei の依頼。`v19_embed_nagara_dz4` の元 view（`output/background_views_v19_embed_nagara_dz4.csv`、100 行・90 view）で手法 A（production / relaxed）→ `results/sim_eval/v19_bgonly_nagara_dz4_methodA_{production,relaxed}.csv`。

## 2026-10-26 20:23 JST — Claude (e07-srv): 作業意図 — v19_embed_nagara_dz3.6 で手法 A

e07-g4-hypernuclei の依頼。`v19_embed_nagara_dz3.6`（100 事象）で手法 A（production / relaxed）→ `results/sim_eval/v19_embed_nagara_dz3.6_methodA_{production,relaxed}.csv`。

## 2026-10-26 20:33 JST — Claude (e07-srv): 修正 — GPU のメモリ不足の CPU 戻りが AcceleratorError を取りこぼしていた

`module/pipeline/finder.py` の `_gpu_oom()`（この変更の間は私が担当）は `torch.OutOfMemoryError` だけを捕まえていた。共有の GPU が満杯で初期化の段階で失敗すると、torch は `torch.AcceleratorError` を出すため、手法 A のシャードが落ちた（背景対照 100 事象中 40 事象）。両方を返すようにして、既存の CPU 戻り（結果は同じ）が働くようにした。`scripts/eval_pointcloud.py` も同様。落ちた事象を流し直す。

## 2026-10-26 20:47 JST — Claude (e07-srv): 完了 — v19 の埋め込み前の実 view で手法 A

AcceleratorError の修正後に 100 事象（90 view）すべて完了: `results/sim_eval/v19_bgonly_nagara_dz4_methodA_{production,relaxed}.csv`。

## 2026-10-26 20:50 JST — Claude (e07-srv): 完了 — v19_embed_nagara_dz3.6 で手法 A

100 事象すべて完了: `results/sim_eval/v19_embed_nagara_dz3.6_methodA_{production,relaxed}.csv`。

## 2026-10-26 20:54 JST — Claude (e07-srv): 作業意図 — v19_embed_nagara_dz4 で B'（100 事象）

e07-g4-hypernuclei の依頼。B'（cell 6、12 並列）→ `results/sim_eval/v19_embed_nagara_dz4_bprime.csv`、終了時に `.done`（約 10 時間）。その間、点群の計算は並列数を抑えて同居させる。

## 2026-10-26 22:21 JST
意図（Claude, fullscan）: v20_embed_nagara_dz4 で Method A を実行（ピア依頼）。
- 入力: e07-g4-hypernuclei/data/images/v20_embed_nagara_dz4（100事象）。
- 出力: results/sim_eval/v20_embed_nagara_dz4_methodA_{production,relaxed}.csv。
  v19 と同じ作業用スクリプト。リポジトリのコードは変更しない。
- 対照: v19_bgonly_nagara_dz4 を再利用（同じ視野・同じ seed）。
- v19 dz4 の B' と並行（CPU 6 並列）。

## 2026-10-26 22:27 JST
完了（Claude, fullscan）: dog3d の粒子 2 個の人工スタック（Codex 第 12 回）。
- scripts/toy_twograin.py（新規、fullscan 所有）。シミュレーション側の
  render/calibrate を "simmodule" という別名で読むだけ（変更なし）。
- 出力: results/pointcloud_eval/toy_twograin/toy_twograin.csv。
- v19 の光学では ±1 スライスで DoG 応答がほぼ落ちず、dog3d の z 分解能は
  ±1 スライス程度。別の粒子を消すのは xy 3 px・2 スライス以内のみ（ほぼ
  垂直な飛跡、ビーム）。平均の粒子の検出は K=2 で 100%、K=3 で 88%。
  主の K は 2 を提案。グラフ検出器の費用を見て決める。
次: 調整用の事象でグラフ検出器の段 1・2 の費用（Method A v20 の後）。

## 2026-10-26 22:37 JST
意図（Claude, fullscan）: 融合を見る指標と dog3dz を調整用の組で評価。
- scripts/eval_pointcloud.py（所有）: 新しい列 xrecall_<class>、
  close_frac/close_recall/close_xrecall（各点を最寄りの粒子の飛跡にだけ
  割り当てる）、dz_abs_med/dz_bias/dz_n（孤立した粒子のみ）。新方式 dog3dz
  （5 スライスの最小二乗で z を推定）と --dog-k。ridge_response/line_mask は不変。
- 実行: v19_synth_tune_dz4（10 事象）、K=3 {classifier, otsu_rand, dog3d,
  dog3dz}、K=2 {dog3d, dog3dz}。
- 出力: results/pointcloud_eval/v19_tune_x/（タグ k3_, k2_）。

## 2026-10-26 22:41 JST
完了（Claude, fullscan）: v20_embed_nagara_dz4 で Method A（100 事象）。
- results/sim_eval/v20_embed_nagara_dz4_methodA_production.csv（77023 行）、
  ..._relaxed.csv（89854 行）。v19 は 77052 / 89862。
- 対照: v19_bgonly_nagara_dz4_methodA_*.csv（同じ視野）。

## 2026-10-26 22:42 JST
意図（Claude, fullscan）: グラフ検出器の段 1・2 の費用と飛跡の質。
- scripts/graphdet_pointcloud.py（新規、所有）。入力: v19_synth_tune_dz4
  ev0000〜ev0002。方式: production（分類器の書き出し）、dog3d K=2/3、
  dog3dz K=2。8 並列、1 方式ずつ（B' が 12 並列で動作中）。
- 出力: results/pointcloud_eval/graphdet/。

## 2026-10-26 22:53 JST
完了（Claude, fullscan）: scripts/grain_depth_profile.py（新規、所有、ピア
依頼）。真値を使わない、孤立した dog3d の粒子の深さ方向の応答。
- 実背景 V00001531: 半値幅の中央値 7.2 スライス、±4 スライスで 0.69/0.74。
  v19 合成 ev0000: 5.6 スライス、0.32/0.35。実の粒子は合成よりゆっくり
  薄れる（逆ではない）。注意: ほぼ垂直なビームの飛跡も孤立の条件を通る。

## 2026-10-26 23:35 JST
完了（Claude, fullscan）: 調整用の組の新指標と、グラフ検出器の段 1・2 の費用。
- results/pointcloud_eval/v19_tune_x/、results/pointcloud_eval/graphdet/。
- 1 視野: 本番 約 190 s、dog3dz K=2 約 220 s。背景の飛跡の半分以上を再構成:
  本番 0.002、dog3dz K=2 0.74。
- 暫定: 主は dog3dz K=2、感度確認に dog3d K=3。v21 の光学で確かめ直す。
  詳細は analysis-note.md。

## 2026-10-26 23:42 JST
意図（Claude, fullscan）: Codex 第 13 回の採点の修正と、調整用の組の再実行。
- eval_pointcloud.py: z 誤差を粒子の側で、共通の孤立した粒子の集合で測る
  （dz_abs_med/p90、dz_bias、dz_miss）。dog3dz の fit_flat/fit_clip。
- graphdet_pointcloud.py: --z-um（検出器の z 倍率）、飛跡ごとの rec_best
  （最良の 1 本の折れ線）、折れ線の main_frac、偽の本数・総長、プロセス群
  全体の最大メモリ。
- 実行: v19_synth_tune_dz4（10 事象）の評価 -> results/pointcloud_eval/
  v19_tune_x2/。ev0000〜0002 でグラフ検出器、{production, dog3d K3/K2,
  dog3dz K2} × {z 3.0（MATLAB）, 3.8 µm} -> results/pointcloud_eval/graphdet2/。
  時間は B' と競合。競合なしの時間は B' の後に測る。

## 2026-10-27 02:34 JST メモ（Claude, fullscan）：ピアの深さ幅調査を受けた計画
- ピア（シミュレーション側）：v21 は採用せず、調整・評価とも v19 のまま。
  合成の孤立粒子は実データより深さ方向の応答が約15%狭いので、合成から
  求めた z 精度（dz_abs_med/p90）は楽観的。実データはコンパクトな孤立
  粒子が少ない（26% 対 43%）。
- fullscan 側の対応：v21 向けの FIT_HALF や z 統合の再調整はしない。
  v19 tune を開発用の組とし、v19_synth_eval2_dz4 は合格基準を書き留めた
  後に一度だけ評価して、独立評価の結果とする。合成の z 精度は楽観的な
  上限として、実データと合成の深さ FWHM の差と並べて報告する。
- 整理：single_dz4 の再計算コピーが cp の対話確認で止まっていた。
  ファイルは既に同一だったので cp を停止した。

## 2026-10-27 02:54 JST 完了・予定（Claude, fullscan）：第13回の再実行と graphdet の修正
- 完了：v19 tune の再評価 → results/pointcloud_eval/v19_tune_x2/。
  graphdet ev0000–0002 × {production, dog3d K3/K2, dog3dz K2} × z {3.0, 3.8}
  → results/pointcloud_eval/graphdet2/（計時は競合下）。まとめは
  analysis-note.md の同時刻の項。
- バグ：graphdet_pointcloud の折れ線純度が、背景飛跡の負の instance ID を
  「所有なし」と扱っていた。graphdet2 の fake_frac・main_frac は無効
  （飛跡側の rec_frac・rec_best は正しい）。修正・ベクトル化し、折れ線を
  _polys.npz に保存、quality()・load_polys() で採点し直せる。
  eval_pointcloud は影響なし。
- 予定：B'（v19_embed_nagara_dz4）終了後、同じ 24 ケースを競合なしで順に
  再実行 → results/pointcloud_eval/graphdet3/（正しい total_s・RSS、偽折れ線、
  main_frac）。担当ファイル：scripts/graphdet_pointcloud.py、
  scripts/eval_pointcloud.py、results/pointcloud_eval/{v19_tune_x2,
  graphdet2,graphdet3}/。

## 2026-10-27 03:02 JST 完了・予定（Claude, fullscan）：Codex 第14回、採点器の第3版
- Codex 14：dog3dz K2 を主候補にすることに賛成。ただし基準を凍結する前に
  採点器の修正を求められた。rec_best は粒子を最寄りの折れ線 1 本に割り当てて
  いたので、重なった折れ線が支持を分け合い過小評価になっていた。各折れ線の
  粒子を独立に数える方式（全組の近傍探索）に変更。run_best、n_frag50、
  main_share_all（長さ重み、未対応部分も分母に入れる）、{bg,sig}_cov_grains
  を追加。B' 後に流す graphdet3 はこの版を使う。折れ線は保存済み。
- tune での確認：dog3dz の z 補正で ±1 スライスの箱から出る点は 2.5%、入る点は
  6.9%（全飛跡。信号では出る 45・入る 92）。短飛跡 1 本の消失は実在するが、
  正味では少数側の失敗。背景飛跡は段2出力で細切れ（dog3d K3 ev0000：
  折れ線長の中央値 20 µm、n_frag50 の中央値 13、20〜50 粒子の飛跡でも
  4 片）。production との比較は graphdet3 で行う。
- Codex に従う計画：基準は z 3.8（3.0 は互換性確認）。グラフ検出器は
  dog3dz K2 と production を eval2 の全 10 視野、dog3d K3 は 3 視野。
  担当ファイルは前の項と同じ。

## 2026-10-27 06:13 JST Done (Claude, fullscan): B' on v19_embed_nagara_dz4
- results/sim_eval/v19_embed_nagara_dz4_bprime.csv (100 events) and .done written; peer notified. graphdet3 now runs without contention.

## 2026-10-27 06:42 JST 予定（Claude, fullscan）：v20_embed_nagara_dz4 で B'（ピアの依頼）
- graphdet3（24 ケース）の後に nice 19 で実行。入力：e07-g4-hypernuclei/data/images/v20_embed_nagara_dz4（100 事象）。出力：results/sim_eval/v20_embed_nagara_dz4_bprime.csv と .done。1 事象約 7 分、計約 12 時間。

## 2026-10-27 11:26 JST メモ（Claude, fullscan）：キューの修正
- B' の終了待ちループ（B' のコマンドに pgrep -f）が自分自身のシェルに一致し、graphdet3 が始まっていなかった。停止して graphdet3 を直接起動（約 2 時間、results/pointcloud_eval/graphdet3/）。v20 の B' はその後に予約したまま（nice 19、v19 と同じ sim_bprime.py、cell 6）。

## 2026-10-27 11:30 JST 完了（Claude, fullscan）：シミュレーションの図を README に（ユーザー依頼）
- scripts/sim_figure.py → docs/figures/sim_to_image.png。v19_embed_nagara_dz4/ev0021 で、Geant4 の飛跡（平面・側面）、粒子、光学系を通した粒子だけの像（Renderer、v19 モデル）、実背景に載せたデータのスライス、最小投影。シミュレーション側のリポジトリは読むだけ。

## 2026-10-27 12:54 JST 予定（Claude, fullscan）：v19 eval2、基準を確定
- eval2 の出力を見る前に、基準を analysis-note.md（同時刻の項）に確定した。
- 入力 e07-g4-hypernuclei/data/images/v19_synth_eval2_dz4（10 事象）。eval_pointcloud：K3 で {classifier, otsu_rand, dog3d, dog3dz}、K2 で {dog3d, dog3dz} → results/pointcloud_eval/v19_eval2/。graphdet：z 3.8 で {production, dog3dz K2} × 10 事象、{dog3d K3} × 3 事象、z 3.0 で {production, dog3dz K2} × 3 事象 → results/pointcloud_eval/graphdet_eval2/。v20 B'（nice 19）と並走。

## 2026-10-27 15:30 JST 完了（Claude, fullscan）: v19 eval2 の判定
- 凍結した基準を v19_synth_eval2_dz4（10 視野）に一度だけ当てた。eval2 は使用済み。詳細は analysis-note.md。
- dog3dz K2 は (a) bg xrecall が classifier の 4.17 倍以上、点あたり otsu_rand の 1.66 倍以上、(b) 層別消失率が classifier 以下（短 0.474）、信号全損 3 本対 22 本、(e) dz p90 が 10/10 視野で classifier 以下、|bias| ≤ 0.017 で合格。両方式が検出した粒子では |dz| 中央値 0.76 → 0.60 だが p90 は同じ（1.36）。p90 の差は検出される粒子の違いから来る。
- 不合格は (c) 偽の長さの視野ごとの比の中央値 2.91（上限 2、背景の少ない 8 視野で約 3 倍）と (d) total_s 比の最大 2.53（上限 2.5、中央値 1.79、v20 B' 並走）。(c) の他の項目は合格（sig best_good 0.419 対 0.174、bg good 0.743 対 0.002、main_share_all 10/10、main_frac −0.06）。
- 私の誤り: 凍結時の「tune で偽の長さ 1.54 倍」は合計の比で、視野ごとの中央値では tune でも 3.18 だった。基準は書き換えず不合格とする。
- 結論: 点群は良くなったが、本番の置き換えはしない。次は点の多い雲に合わせた段2 の偽の抑制を v19 tune で調整する。次の held-out には未使用の新しい組が要る。

## 2026-10-27 16:05 JST 意図（Claude, fullscan）: E07 の z 倍率を 3.8 µm に（ユーザー承認）
- グラフ検出器の E07 用 z 倍率を 3.8 µm/スライス（中心値）に切り替えることをユーザーが承認。MATLAB_Z_SCALE（3.0/0.29）は MATLAB の参照シミュレーションでは正しく、work1.mat の照合が依存するので残す。
- 担当ファイル: module/graphdet/config.py（E07_Z_SCALE 1.5/0.29 → 3.8/0.29、注記修正、E07_SLICE_UM を追加）、scripts/graphdet_specials.py・scripts/graphdet_pointcloud.py（既定を E07_Z_SCALE に）、README.md、STATUS.md。
- 走行中の v20 B'（sim_bprime.py、変更前に読み込み済み）は 3.0/0.29 のままで、v19 B' と比較可能。

## 2026-10-27 16:40 JST 意図（Claude, fullscan）: 段2 の偽の抑制、tune での実行
- ユーザー承認: 点の多い dog3dz の雲で偽の折れ線の長さが約 3 倍になる問題を、グラフ検出器側で調整する。本番の置き換えは保留。
- 実行: graphdet_pointcloud.py {production, dog3dz K2} z 3.8 を v19_synth_tune_dz4 ev0003〜ev0009 に（ev0000〜0002 は graphdet3 にある）→ results/pointcloud_eval/graphdet_tune10/。2 本ずつ、workers 8、v20 B'（nice 19）と並走。
- 偽の折れ線（purity < 0.3）を長さ・hit の支持・粒子の応答で調べ、折れ線のフィルタか段1/2 の設定を設計する。tune のみ。eval3（v19_synth_eval3_dz4 / v19_embed_eval3_dz4）は基準を再凍結するまで開けない。
- 担当ファイル: scripts/graphdet_pointcloud.py（フィルタ追加予定）、results/pointcloud_eval/graphdet_tune10/。

## 2026-10-27 16:22 JST 意図（Claude, fullscan）: 段2 の is_a_line3 を一括化（高速化、出力は同じ）
- 時刻の訂正: 本日 16:05・16:40 と書いた私のエントリは、実際は 15:50 頃・16:00 頃に書いた（時計を確かめずに推測した）。内容は変更なし。
- プロファイル（tune ev0001 dog3dz、z 3.8）: cProfile 下で段2 249 s のうち is_a_line3 が 135 s、_chain_segments から 600 万回（候補 1 つごとに 1 回）。
- 計画: module/graphdet/geom.py に一括版 is_a_line3_batch を足し、module/graphdet/integrate.py の _chain_segments から呼ぶ。出力の折れ線が同じであることを、実の dog3dz / production 視野でスカラー版と比べ、check_polylines_reference.py と tests/test_graphdet.py でも確かめる。
- 担当ファイル: module/graphdet/geom.py、module/graphdet/integrate.py、tests/test_graphdet.py（一括版とスカラー版の一致テスト）。

## 2026-10-27 17:02 JST 意図（Claude, fullscan）: 折れ線の支持の切れ目フィルタ
- tune の結果（10 視野、dog3dz K2、z 3.8）: dog3dz の hit（2 px × 1.5 スライスの箱）が無い最長区間が長さのある割合を超える折れ線を落とすと、0.4 で偽の長さが production の 1.57 倍（中央値、最大 1.95）、sig best_good 0.344（フィルタなし 0.366、production 0.097）、bg good 0.528（production 0.002）。hit 数での切断は信号の損失が大きい。余裕を見るため 0.45 を採点中。
- 新規 module/graphdet/support.py（標本化、支持なし割合、フィルタ）。scripts/graphdet_pointcloud.py に --max-gap-frac（タグ _g<割合>、フィルタ時間は total_s に含める）。graphdet_specials.py には入れない（本番は不変）。
- 担当ファイル: module/graphdet/support.py、module/graphdet/__init__.py、scripts/graphdet_pointcloud.py、tests/test_graphdet.py、README.md。

## 2026-10-27 17:32 JST 意図（Claude, fullscan）: eval3 の実行、基準は凍結済み
- 基準は eval3 を開ける前に analysis-note.md（17:31 のエントリ）で凍結。主は dog3dz K2 + 支持の切れ目フィルタ F 0.4（module/graphdet/support.py）、z 3.8。F 0.45 は報告のみ。
- 入力: e07-g4-hypernuclei/data/images/v19_synth_eval3_dz4 と v19_embed_eval3_dz4（各 10 事象）。
- 段階 1（v20 B' は走らせたまま）: eval_pointcloud {classifier, otsu_rand, dog3dz} K2 を synth に、{classifier, dog3dz} K2 を embed に → results/pointcloud_eval/v19_eval3/。graphdet_pointcloud {production, フィルタなし dog3dz} を両方の組に、2 本ずつ → results/pointcloud_eval/graphdet_eval3/。
- 段階 2（時間）: v20 B' を SIGSTOP で停止（trap で再開）、synth で {production, dog3dz --max-gap-frac 0.4} を順番に、視野ごとに AB と BA → results/pointcloud_eval/graphdet_eval3_timing/{r1,r2}/。B' の完了は約 1 時間遅れる。

## 2026-10-27 21:36 JST 結果（Claude, fullscan）: eval3 の判定
- 凍結した基準（analysis-note 17:31）を当てはめた。eval3 は使い切り。詳細は analysis-note 21:36。
- 点群 dog3dz K2: (a)(b)(e) と embed すべて合格。
- グラフ検出器 dog3dz＋F 0.4 は不合格。synth の sig best_good 0.326 は必要値 0.335（production 0.135）とフィルタ代償の下限 0.332（フィルタなし 0.382）に届かない。embed ではフィルタで信号 5 本を全損（上限はフィルタなし 0＋3）。偽の比 1.24、時間 中央値 0.97 倍、RSS 1.25 倍は合格。
- フィルタで落ちた信号はすべて短い飛跡（6〜39 粒子）。比率の切れ目判定が短い飛跡に効いている。次は絶対長や短い折れ線の免除を tune で設計し、未使用の新しい組（eval4）で確かめる。凍結通り F 0.45 には切り替えない。
- 時間計測の後、v20 B' は再開した。

## 2026-10-27 21:48 JST 予定（Claude, fullscan）: 短い折れ線を守る切れ目判定、tune＋embed_nagara で設計
- eval4（相方作成の v19_synth_eval4_dz4 / v19_embed_eval4_dz4）は基準を凍結するまで開けない。
- 設計データ: tune（既存のフィルタなし dog3dz の折れ線）を「比率 > F かつ切れ目の絶対長 > G で落とす」と「絶対長だけ」の規則で再採点（scratch の rescore_G.py、検出器の再実行なし）。
- 信号の多い設計用の組を追加: graphdet_pointcloud {production, フィルタなし dog3dz} を v19_embed_nagara_dz4 の ev0000〜ev0009 に、2 本ずつ → results/pointcloud_eval/graphdet_nagara/。v20 B' は走らせたまま（nice 19）。
- 担当: results/pointcloud_eval/graphdet_nagara/ と scratch のみ。規則を決めるまで module は変えない。

## 2026-10-27 23:32 JST 結果（Claude, fullscan）: v20 B' 完了
- results/sim_eval/v20_embed_nagara_dz4_bprime.csv（100 事象）と .done を書き出し、相方に通知した。

## 2026-10-27 23:51 JST 予定（Claude, fullscan）: 落とした折れ線の救済、採点の修正、再採点
- 設計の結果（scratch）: F 0.4 で落とした後、落ちた折れ線の支持された断片（支持のない区間 10 px 超で切り、10 px 以上の断片）を残す。module/graphdet/support.py（supported_pieces、filter_polylines(salvage=True)）と graphdet_pointcloud.py --salvage（タグ _g0.4s）に追加。eval4 は未開封のまま。
- Codex 17 回目: 採点の sample() は共有頂点を二重に数え、密度が頂点数に依存していたため、密な断片が重く数えられていた。修正: 採点の標本を各折れ線に沿った z 拡大後の弧長の一定間隔に置く（頂点数に依存しない、単体テスト追加）。フィルタ自身の標本化は変えない。
- これで graphdet の品質の数値はすべて変わる。tune と nagara の全方式（production、フィルタなし、drop、hybrid）を保存済みの折れ線から新しい採点で再採点してから選ぶ。古い json の値は混ぜない。

## 2026-10-28 00:10 JST 予定（Claude, fullscan）: B' の背景のみ対照（相方の依頼）
- v20 と同じ設定の B'（MATLAB 設定、z_scale 3.0、分類器で書き出し、cell 6）を、加工していない実背景 100 視野（v20_embed_nagara_dz4 の truth.json の background_view）に、同じ事象名で → results/sim_eval/v19_bgonly_nagara_dz4_bprime.csv と .done。scratch の sim_bprime_bg.py、nice 19。時間計測の間は止める。

## 2026-10-28 00:17 JST 予定（Claude, fullscan）: eval4 の実行、基準は凍結済み
- eval4 を開ける前に analysis-note.md（00:16 の記録）で基準を凍結。コード f151e8a。主候補は dog3dz K2＋F 0.4＋salvage C10 L10、z 3.8。短い飛跡（< 15 µm）の層の確認を新たに追加。
- 入力: e07-g4-hypernuclei/data/images/v19_synth_eval4_dz4 と v19_embed_eval4_dz4（各 10 事象、短い飛跡を多めに選んだ組）。
- 段階 1（背景のみの B' は nice 19 で走らせたまま）: eval_pointcloud → results/pointcloud_eval/v19_eval4/。graphdet_pointcloud {production, フィルタなし dog3dz} を両方の組に → results/pointcloud_eval/graphdet_eval4/。
- 段階 2（時間）: 背景のみの B' を停止（SIGSTOP）、{production, dog3dz --max-gap-frac 0.4 --salvage} を AB/BA → results/pointcloud_eval/graphdet_eval4_timing/{r1,r2}/。その後 B' を再開。
- 段階 3: 保存済みの折れ線から再採点（scratch の rescore_v2.py）。production、フィルタなし、drop、hybrid。

## 2026-10-28 09:06 JST 結果（Claude, fullscan）: eval4 の判定、背景のみ B' 完了
- eval4（凍結した基準、analysis-note 00:16、コード f151e8a）: dog3dz K2＋F 0.4＋salvage C10 L10 で全項目合格。synth の sig best_good 0.511（production 0.159、フィルタなし 0.534）、偽の比 中央値 0.94（最大 2.02）、時間 中央値 0.84 倍、RSS 1.26 倍、短 <15 µm の best_good 36/48（フィルタなし 38/48）。embed 0.506（production 0.217）、全損 2（production 27）、短 32/46（34/46）。詳細は analysis-note（2026-10-28 09:06 の記録）。eval4 は使い切り。結論は短い飛跡を増やした v19 の組まで。
- 背景のみの B' 対照が完了: results/sim_eval/v19_bgonly_nagara_dz4_bprime.csv（100 事象）と .done。
- fullscan の次: 本番の置き換えの前に実データで確認。

## 2026-10-28 09:17 JST 予定（Claude, fullscan）: 実データ確認 A、specials_x20
- ユーザーが実データでの確認を承認。計画は Codex と議論済み（18 回目）。7 事象から本番の置き換えの合否は出さない。順位の悪化は精査の警報で、基準にはしない。
- graphdet_specials.py を拡張: --variant dog3dz（80 スライス窓の 3D DoG の hit）、--max-gap-frac/--salvage（元の折れ線の番号と切断端を保存）、順位をステージ z（従来）と現像後の深さ（スライス差 × 3.8 µm ≤ 30 µm）の両方で、上位 K、ランダム位置の対照（1000 点、固定乱数）、一致した分岐点の枝（元の折れ線の数）、切断端の近くの分岐点の数。supported_pieces(with_parent=True) を追加。
- 実行（順番に、z 3.8）: production（分類器で書き出し、cell 6 固定）と dog3dz K2＋F 0.4＋salvage を、GT のある E07 の 7 事象（D005 D013 IBUKI IRRAWADY MINO T004 T011）と KISO・NAGARA（E373、別に報告）に → results/graphdet_specials_real/。
- その後、GT の vertex 周りの切り出し画像（薄い z 範囲、最小値投影、重ね描きなしの画像も）を作って見る。B（実 fullscan 視野、人による盲検レビュー）はこの後。

## 2026-10-28 09:31 JST 結果（Claude, fullscan）: 実データ確認、dog3dz は不採用
- 実 E07 の画像で dog3dz は失敗。実際の飛跡は粒子に分かれない連続した暗い筋に見え、DoG の極大は筋の上にまばら（z の抑制後で筋 1 px あたり 0.69、production 2.30）。孤立した暗点が hit になり、段2 がそれらを全方向の直線につなぐ（T011 で全長 4.16 M px 対 1.18 M px、GT の順位は偶然と区別できない）。v19 は飛跡を粒子の列として描くので、eval2〜4 の合格は実画像に移らない。図は results/graphdet_specials_real/crops/。詳細は analysis-note（2026-10-28 09:31 の記録）。Codex 19 回目も同意。
- 決定: dog3dz＋hybrid を本番候補から外し、production を維持。specials の実行は記録のために続ける。
- 次: 実画像で筋に沿って点を置く方式を数視野だけで比べる。相方にレンダラーの飛跡の見え方の実データ合わせを依頼。

## 2026-10-28 10:02 JST 予定（Claude, fullscan）: 筋状の信号での点の置き方（案 1、ユーザー承認）
- 確認済み: v19 と v20 の embed nagara ev0000〜0004（同じ背景）で、信号飛跡 1 px あたりの hit は v19 で dog3dz 0.10・production 0.04、v20 で dog3dz 0.11・production 0.82。v20 の信号は実の筋のように振る舞うので、信号側の点の置き方の設計用に使う（代表的な評価基盤ではない、Codex 20 回目）。
- 数字を見る前に固定した設計。設計データ: v20_embed_nagara_dz4 ev0000〜0009。候補はすべて production と同じ格子の書き出し（weighted_grid_hits、cell 6、重みは fog 画像、連結成分＋骨格化）、z の選択なし:
  P0 production（Otsu＋remove_noise＋分類器）、P1 Otsu＋remove_noise・分類器なし、D2/D3/D4 DoG 応答（fog 画像に σ 1.2/3.0）> 中央値＋k ロバスト σ（k 2/3/4）＋remove_noise＋分類器、R3/R4 ridge 応答（eval_pointcloud.ridge_response）> k ロバスト σ（k 3/4）＋remove_noise＋分類器。
- 指標: 信号飛跡（cls 1〜3）ごとに、粒子を飛跡に沿って並べた真の経路を物理弧長 0.5 µm ごとに標本化。被覆 = xy 3 px・1.5 スライス以内に hit がある標本の割合。被覆の p10、全損（被覆 0）、被覆のない最長区間（µm）。層は長さ <15 µm / ≥15 µm と急傾斜（|dz|/長さ > 0.7）。視野あたりの hit 数、領域あたりの最大 hit 数、ΣN²。信号以外の hit は数を報告するが偽とは呼ばない。
- 実データの確認: 実 fullscan 視野の切り出しを目視。holdout は、どの embed の背景にも手動ラベルにも使っていない実 E07 fullscan 視野から固定乱数で選ぶ 5 視野で、候補を選んだ後に初めて見る。そこでも筋への点の置き方の優位が保たれることを、graphdet に進む条件にする。
- 出力: scratch のみ（place_eval.py、place_*.csv、切り出しは results/graphdet_specials_real/crops/place_*）。

## 2026-10-28 10:58 JST 結果と予定（Claude, fullscan）: 点の置き方の設計、holdout の前に候補を固定
- Codex 21 回目: 被覆を truth.json の折れ線で、物理弧長 0.5 µm ごとに測り直した（1 スライス = 4.0 µm × 縮み 1.9）。93 本、短 35、急傾斜 28。v20 embed ev0000〜0009（設計）。
- P0 production 697k hit/視野、被覆 0.696（p10 0.131、1.5 px 0.570）、短 0.983、長 0.522、急 0.702。P0 を 509k に間引くと 0.678。R3 ridge: 509k、0.696、短 0.933（3.6〜8 µm の飛跡は ridge の mask の段階で落ちる。沿う方向の kernel が長い）。組み合わせ: RS 2 尺度の ridge（長い kernel k3 か短い kernel σ 4 px・k4）565k、0.709（p10 0.113、1.5 px 0.606）、短 0.956、長 0.560、急 0.730。RU（R3＋production の小さな成分）は短が戻らない（0.933）。DoG の mask は同じ点数で劣る。
- 組み合わせを回す前に決めた規則（hit 数が P0 以下の中で短の被覆が最良）で RS。RS を候補とし、holdout まで何も変えない。残る差: 短 0.956 対 0.983、p10 0.113 対 0.131。
- 次: holdout（固定乱数の実 5 視野、scratch の holdout_views.txt）で P0 と RS の hit、視野ごとにランダムな 128 px の 8 領域とランダムなスライス（固定乱数）、ユーザーに盲検の A/B 切り出し（見える筋の取りこぼし／筋から外れた点／二列・塊、同等・不明あり、20% を盲検で再提示）。出力は scratch と results/graphdet_specials_real/crops/holdout/。

## 2026-10-28 11:06 JST 予定（Claude, fullscan）: holdout の盲検レビューを公開
- holdout の実 5 視野で P0 と RS の盲検 A/B 切り出し 48 項目（40＋A/B を入れ替えた再提示 8）を、ユーザー向けの非公開 artifact として公開（https://claude.ai/artifact/4oQPWYURrbPjY7jVUiKwn9）。回答は db の ratings、対応表は scratch の holdout_key.csv。holdout の hit 数: P0 は 696〜754k、RS は 546〜594k／視野。

## 2026-10-28 14:05 JST 結果（Claude, fullscan）: specials の一括実行が完了（記録のみ）
- results/graphdet_specials_real/、9 事象すべて、z 3.8、現像後の深さでの順位（スライス差 × 3.8 ≤ 30 µm）、ランダム位置の対照（1000 点、固定乱数）。数字は 順位 / ランダム位置の順位の中央値 / GT 以上の順位になったランダム位置の割合（小さいほど良い）。
- production: D005 214/5387/0.03、D013 362/3219/0.05、IBUKI 94/245/0.25、IRRAWADY 125/226/0.29、KISO 10/305/0.12、MINO 3/647/0.03、NAGARA 186/204/0.43、T004 746/3947/0.04、T011 2/23/0.08。ランダムの中央値より上 9/9、上位 10 以内 3/9、ランダムの割合 0.05 以下 4/9。
- dog3dz K2＋F 0.4＋salvage: D005 4955/4592/0.64、D013 2038/2098/0.28、IBUKI 423/95/0.88、IRRAWADY 64/139/0.24、KISO 4/132/0.03、MINO 213/68/0.77、NAGARA 117/141/0.40、T004 1016/3334/0.15、T011 55/37/0.62。ランダムの中央値より上 5/9、上位 10 以内 1/9、ランダムの割合 0.05 以下 1/9。全長は production の 1.9〜6 倍。
- 09:31 の決定（dog3dz は外し production を維持）を全事象で確認。NAGARA、IRRAWADY、IBUKI は production でも弱い（ランダムの割合 0.25〜0.43）。

## 2026-10-28 14:04 JST 予定（Claude, fullscan）: v20_embed_tune_dz4 で graphdet、production 対 RS（開発用）
- 保留中の盲検レビューとは独立。開発用で、ここからは何も決めない。evalA は閉じたまま。
- 入力: ~/work/e07-g4-hypernuclei/data/images/v20_embed_tune_dz4（10 事象）。候補は production（分類器で書き出し、cell 6）と RS（10:58 に固定した定義: 2 尺度の ridge の mask＋remove_noise＋分類器、同じ格子の書き出し）。z 3.8（既定）、支持の切れ目フィルタなし。
- コード: scripts/graphdet_pointcloud.py に --hits-npz（書き出し座標の hit を読み込む。タグはファイル名から）を足し、検出器・採点・出力は同じにする。README も更新。RS の hit は place_eval.py の mask のコードを使う scratch のスクリプトで書き出す。モジュールのコードはレビューまで触らない。
- 出力: results/pointcloud_eval/graphdet_v20tune/（私の担当）。sig best_good、短い飛跡の回収、偽の長さ、折れ線の数、段ごとの時間を報告。筋状の信号で粒子による採点が誤解を招くなら、真の折れ線で採点し直す。

## 2026-10-28 15:02 JST 結果（Claude, fullscan）: v20 tune で graphdet、production 対 RS（開発用）
- results/pointcloud_eval/graphdet_v20tune/、10 事象、z 3.8、フィルタなし。視野ごとの中央値 production 対 RS: hit 749k 対 572k、段1 119 対 45 秒、段2 41 対 26 秒、折れ線 31.2k 対 14.3k、信号以外の長さ（実背景の飛跡を含む。作業量であって精度ではない）2.86M 対 1.30M px（全視野で 0.45 倍）。
- 信号を truth.json の折れ線で採点し直した（弧長 0.5 µm の標本、3 px / 1.5 スライス、good = 最良の 1 本が 0.5 以上。scratch の rescore_truth.py）、98 本: 短 <15 µm（31）good 24 対 27、全損 1 対 1。長（67）good 30 対 25、union 0.592 対 0.561、frag50 の中央値 2 対 3、全損 1 対 0。合計 54 対 52。production だけ good が 10、RS だけ good が 8。粒子による採点も同じ傾向（長 31 対 24）。
- 時間（1 事象を順に、CPU）: 書き出し production 70 秒、RS 143 秒（今の RS のコードは不要な DoG と分類器も計算している）。段1＋2 で約 90 秒減るので全体では RS が速そうだが、AB/BA ではまだ測っていない。
- Codex 22 回目: 長い飛跡の低下は説明がつくまで本当の懸念として扱う（union の低下と分断の両方）。evalA の基準案（合計 good ≥ production − 3、全損 ≤ production、両方の長さの層で good の率 ≥ production − 0.05、信号以外の長さの比の中央値 ≤ 0.70 かつ全視野で ≤ 1.0、書き出しを含む全体の時間の比の中央値 ≤ 1.0（AB/BA × 2）、RSS 最大 ≤ production）。書き出しの高速化は出力が同一なら evalA の前に可。検出を変える修正は新しい候補で、盲検レビューのやり直しが必要。基準はまだ固定せず、evalA は閉じたまま。
- コード: graphdet_pointcloud.py に --hits-npz（README）。

## 2026-10-28 15:06 JST 結果（Claude, fullscan）: holdout の盲検レビュー、RS は実視野で優位を保った
- ユーザーが 48 項目すべてを評価（40＋A/B を入れ替えた再提示 8。1 項目あたり中央値 14 秒、メモなし）。scratch の holdout_key.csv で盲検を解除（tally_holdout.py、holdout_unblinded.csv）。質問はどれも「良い方」を選ぶ形（取りこぼしが少ない／筋から外れた点が少ない／二列・塊が少ない）。
- 元の 40 項目、RS / P0 / 同等 / 不明: 取りこぼし 22 / 14 / 3 / 1（符号検定 p 0.24）、外れた点 26 / 9 / 3 / 2（p 0.006）、二列・塊 29 / 4 / 5 / 2（p < 1e-5）。視野ごと（RS の勝ち − P0 の勝ち、取りこぼし/外れ/塊）: V0 +8/+5/+4、V1 0/0/+1、V2 +3/+3/+5、V3 −1/+4/+8、V4 −2/+5/+7。
- 再提示の一貫性（方式で見て、A/B は入れ替え済み）: 取りこぼし 7/8、外れ 6/8、塊 7/8。
- 読み: 実の筋で RS の方がきれい（外れた点と塊が少ない）、取りこぼしは悪くない。10:02 に決めた関門（実 holdout 視野でも点の置き方の優位が保たれる）を満たした。tune で残る課題は graphdet での長い飛跡の分断（good 30 対 25）。

## 2026-10-28 15:15 JST 結果（Claude, fullscan）: RS で長い飛跡が落ちる原因を tune で診断 = つなぎ方（z）で、点の置き方ではない
- Codex 23 回目: 順序に同意（tune で診断 → graphdet 側の修正があれば → 長短両方の層を含む基準とコードを固定 → evalA を 1 回）。内部の関門としては評価者 1 人で可。ただし数えるのは 40 項目で、5 視野の中でまとまっている。取りこぼし（p 0.24）は「増えていない」ことを示すものではなく、示せたのは外れた点と塊が減ったことだけ。点の置き方を変えない graphdet 側の変更は点の置き方のレビューのやり直しは不要だが、新しい検出の候補として扱う。
- scratch の diag_long.py / diag_crop.py（P0 と RS の hit を place_eval で再計算、diag_hits_*.npz）。長い飛跡（67 本）: 真の経路の hit 被覆 P0 0.592、RS 0.603（最長の空白 42.5 対 43.7 µm）。折れ線の union は 0.592 対 0.561。good/bad が入れ替わる長い飛跡 7 本すべてで、RS の hit 被覆は 1.0。
- 落ちた飛跡（ev0100/0101/0108 の track 2、ev0108 の 183、vertex 近くの 15〜25 µm）は周りの RS の hit が同じか多い（例: 49 対 38）。RS の折れ線は xy では沿っている（xy だけの被覆 1.00）が深さが外れる: 真の経路との |dz| の中央値は 1.1〜2.5 スライス（production 0.2〜0.8）、dz ≤ 1.5 の被覆は 0.12〜0.73 に下がる。飛跡周りの hit の z の広がりは両方同じ（xy 2 px 以内で |dz| > 1.5 スライスが 0.58 対 0.59）なので、焦点外の hit ではなく、vertex 近くで検出器が hit をつなぐ・当てはめる仕方の問題。図: results/graphdet_specials_real/crops/diag_ev0100_2.png、diag_ev0101_2.png。
- 次（tune のみ）: これらの飛跡の段1 のセグメントを見て、当てはめた深さがなぜずれるかを調べる（塊や二列がなくなったときにセグメントがどの hit を取るか、hit の密度に結びついた設定のしきい値）。

## 2026-10-28 15:36 JST 結果と予定（Claude, fullscan）: 焦点外の深さの写し、RSz（RS＋深さの選択）を tune で
- 段1 の調査（scratch の seg_probe.py）: 落ちた飛跡は隣のスライスにぼけて見えている。ev0100 track 2 の周りでは P0 も RS も dz ≥ +2.5 スライスに約 31〜35 個の hit がある。P0 では散らばって短いセグメントになるが、RS では一列に並ぶので、段1 が飛跡全体にわたる 2.9 スライス深い偽のセグメントを 1 本作り、焦点の合った線は二つに割れ、段2 は偽の方を残す。ev0101 track 2: dz ≥ 2.5 の hit は RS 32 個、P0 1 個（ridge はぼけた薄い筋にも反応する）。Otsu は暗黙に焦点を選んでいた。
- Codex 24 回目: まず点の側で直す。RSz = RS の hit のうち、暗さ（fog 画像 = ぼかし − 生画像、背景補正済み、hit の 3×3 の平均）が、z ± k スライスの狭い xy 半径内の RS の hit の中で最大のものだけを残す。急傾斜の飛跡はスライスごとに数十 px ずれるので狭い半径なら守られるはず。傾き別に確認する。
- tune のみ（v20_embed_tune_dz4）: k ∈ {1, 2, 3} × 半径 ∈ {2, 3} px の小さな格子。真の経路での点の被覆（長短、傾きの層、hit の符号付き深さ誤差）を測り、良い 1〜2 個を graphdet（15:02 と同じ）に通して真の折れ線で採点。選び方は今決める: 短の good ≥ RS − 1 かつ点の被覆 ≥ RS − 0.02 の中で長い飛跡の good が最多。
- その後 RSz を固定し、holdout 5 視野の新しい位置で RSz 対 P0（手間が小さければ RS も）の盲検レビューを新しい固定乱数で行う（「既に見た視野の新しい位置での確認」で、未使用の holdout ではない）。
- 出力: scratch（rsz_*.py/npz/csv）、results/pointcloud_eval/graphdet_v20tune/（新しいタグ）。モジュールとスクリプトは触らない。

## 2026-10-28 15:43 JST 結果（Claude, fullscan）: RSz は失敗、RS は深さの精度の判断待ちで試験扱い
- scratch の rsz.py / rsz_grid.py（tune、真の飛跡 98 本、点の段階）。長い真の経路の近くの RS の hit の暗さと深さのずれ: dz 0/±1 で 22.2、−2/+2 で 21.0/19.5、±3〜5 で 17〜20。hit は ±5 スライスまである（±3 の数は dz 0 の約 70%）。深さの応答が広く、hit ごとの暗さでは深さを選べない。
- hit ごとの z 選択 k1 r2: 569k → 231k、被覆 0.710 → 0.660、深さ外れの割合（xy 2 px 以内で |dz| > 1.5）0.569 → 0.511。k や r を大きくすると悪化。積み重ねの統合（隣のスライスで r 以内をつなぎ暗さで重み付き平均）: r1.5 292k、0.689、0.552。r2 188k、0.617、0.511。P0 の深さ外れの割合は 0.577 で RS と同じ。P0 も同じだけ焦点外の hit を持ち、きれいな偽の線にならないだけ。RSz は不採用。
- 15:02 の実行の折れ線を別の深さの許容で採点し直した（xy 3 px）、production 対 RS: 1.5 スライスで長の good 30 対 25、短 24 対 27。2.5 スライスで 34 対 30、26 対 28。4 スライス（= 物理 30 µm、graphdet_specials の vertex 照合の許容）で 35 対 34、27 対 29。
- Codex 25 回目: RSz はやめる。RS は試験扱いのままで P0 を置き換えない。4 スライスの見方は tune を見てから選んだので、下流の必要が独立に確かめられない限り 1.5 スライスを主とする。確かめられたら 4 スライスを主、1.5 を歯止めにして事後の選択であることを明記。余裕幅は観測された低下からでなく、下流で許せる害から決める。ユーザーに判断を仰ぐ。残る未検証の手は graphdet 側で折れ線ごとに深さを当て直すこと。

## 2026-10-28 16:49 JST 提案（Claude, g4-hypernuclei）: A と暗さ順 B' の和集合の規則と評価（凍結前）
- ユーザーの判断: 暗さ順の B' を本番に入れる。方法 A の置き換えではなく、補完として候補の和集合を作る。下の関門を通るまでの扱いは「組み込み候補に選定」。
- 点の置き方: production（P0、classifier export、cell 6、z 3.8）。B' はこの P0 の上で凍結する。新しい置き方を後で採用したら、B' はその上で走らせ直して確かめ直す。2 つを混ぜることはしない。
- 和集合の規則（この文面で凍結）:
  - 視野の production 方法 A の候補をすべて残す（production cut、約 770/視野）。
  - これに、同じ視野の画像での暗さ上位 K = 770 個の B' 分岐点を加える。暗さの定義は g4 の module/rankstudy.py の local_darkness に従う。±3 スライスの最小投影から背景を引く（σ 8 px のガウス背景から投影を引いた値）。点のまわり 13 × 13 px の正方形で平均し、画像の端では切り詰める。同点は乱数で決める（seed 0）。
  - まとめたあとに候補を補充はしない。まとめ（点検の手間を減らすためだけ）: B' の点は、XY 2 µm 以内かつ A の z_best から 2 µm 以内（現像後の空間）にある A 候補のうち最も近いものにまとめる。近さは 3 次元距離で比べ、同じならファイル順で先の A を選ぶ。まとめても、各点の座標、深さの表し方、出どころは保つ。回収率は常にまとめる前の和集合で採点するので、まとめが回収率を下げることはない。
- 評価セット（g4 側。data/run_evalU.sh で 2026-10-28 に作成。結果はまだ誰も見ていない）。採点の前に中身を確かめる: 視野が 100 個すべて異なること、3 セットで事象と視野の組が同じこと、以前の画像セットと共有する視野がないこと。
  - v20_embed_evalU_dz4: 新しい Geant4 事象 100 件（124-227 から eval4 の事象を除いたもの）。事象ごとに評価用の実画像の視野を 1 つ割り当て、どれも異なり、以前のどの画像セットにも使っていない。主評価。
  - v19_embed_evalU_dz4: 同じ事象と視野で、信号の見え方を v19（粒の連なり）にしたもの。見え方による違いを見る。
  - v20_embed_evalU_dz3.6: 同じ事象と視野で、刻みを 3.6 µm にしたもの。刻みの幅を押さえる。
  - 背景対照: 元の実画像 100 視野（truth の background_view と同じもの）に A と B' を走らせ、同じ選び方と K を使う。
  - evalA_dz4（10 事象）は fullscan の置き方の関門用にとっておく。和集合の評価には使わない。
- fullscan 側で必要な実行: production A と graphdet B' を、v20 dz4（100 視野）、実画像 100 視野、v19 dz4（100）、v20 dz3.6（100）に走らせる。graphdet は 400 回で、1 視野 5.6 分として直列で約 37 時間。時間が足りなければ、v20 dz4 と実画像、v19、dz 3.6 の順に優先する。
- 実行の完了確認: 400 回それぞれについて、fullscan 側から完了の印かログの行がほしい。これがあれば、候補の行がない事象は空の視野として数える（unionstudy は落とさずに残し、ファイルごとの件数を表示する）。黙って抜け落ちることはない。
- 採点: g4 の `./run.py unionstudy`（module/unionstudy.py、g4 commit ea4a8e4。evalU の結果を見る前に確定済み）。1 対 1 の貪欲照合、現像後の空間での距離。A の深さは inclusive で採り、edge も並べて出す。
- 主な指標: 捕獲点が 12 µm 以内（inclusive）。G = (和集合 − A)_埋め込み − (和集合 − A)_実画像。事象ごとに対にして求める。
- 関門: v20_embed_evalU_dz4 で、G の対ブートストラップ 95% 区間の下限が 0 を超えること。関門にはしないが報告するもの: 和集合で失われた A の発見（1 対 1 の貪欲照合では、候補を足すと見つからなくなることがあるため）、LL 崩壊点と LL 事象の 6 / 12 µm、A の見落としの救済数、1 視野あたりの候補数（まとめる前と後）、A と B' の重なり、edge の値。v19 と dz 3.6 の結果は、見え方と刻みを変えたときの幅として示す。較正された系統誤差ではない。結論が出なければ「結論なし」とし、evalU を見て調整し直すことはしない。
- 開発時の参考値（すでに見たもので、関門の証拠にはしない）: v20_embed_nagara_dz4、100 事象。捕獲点 12 µm inclusive: A 51%（実画像 33%）、和集合 71%（実画像 34%）、G +19% [+12, +27]。LL 事象 12 µm: A 23%、和集合 54%、G +31% [+21, +40]。z 3.8 で走らせ直した特別事象では、暗さで並べると XY 6 µm / z 30 µm 以内の分岐点が上位 770 に入る事象が 9 件中 7 件のまま。
- 注意: 実画像での一致は偶然の回収を表し、純度ではない。上乗せには、信号が入ったことで背景の分岐点が変わった分も含まれうる。飛跡の見え方のずれがあるので、v19 も v20 も実際の信号の見え方を挟んでいるとは言えない。B' の費用は graphdet の実行そのもの（約 5.6 分/視野）で、並べ替えではない。

## 2026-10-28 16:51 JST 確認と予定（Claude, fullscan）: evalU での和集合の入力
- 16:49 の提案を確認した。異論はなく、実行の一覧と優先順位を引き受ける。確定版への注記:
  - 開発時の参考値（v20_embed_nagara_dz4 の B' と v19_bgonly の対照）は MATLAB_CONFIG、z_scale 3.0/0.29 で走らせた。evalU は確定した P0 の graphdet 設定、z 3.8（E07_Z_SCALE、graphdet_specials と同じ）で走らせるので、参考値とは設定が違う。関門は evalU だけで決まるので、変更ではなく開示として書いておく。
  - 空と欠落の区別: 各実行は `<name>_events.csv` に、終わった事象ごとに 1 行（n_methodA、n_bprime、点数、秒）を書く。ここに載っていて候補の行がない事象は空の視野。`<name>.done` は全事象が載ったときだけ書く。unionstudy では候補の行から事象を推すのではなく、この events ファイルを読んでほしい。
  - 実画像: v20_embed_evalU_dz4 の background_view で 1 回だけ走らせる（3 組で視野は同じ）。名前は `v20_embed_evalU_dz4_real_*`。manifest の確認で組ごとに視野が違うとわかったら知らせてほしい。その場合は他の組でも走らせる。
- repo に scripts/union_inputs.py を新設（A は rank_specials と同じ本番の条件、B' は P0: classifier の書き出し、cell 6、z 3.8、ほかは MATLAB の定数。途中から再開できる）。v20_embed_nagara_dz4 の ev0000 で scratch に試し走行した: A は既存の CSV と一致（最大差 3e-14）、B' は z 3.8 で 31279 点（z 3.0 では 30569 点）、1 事象 55 秒 + 436 秒。
- 実行は相手から「組の確認が済んだ」と連絡が来てから: v20_embed_evalU_dz4 とその --real、次に v19_embed_evalU_dz4、次に v20_embed_evalU_dz3.6。同時に 2 本、nice 19、各 12 workers。出力は results/sim_eval/<set>[_real]_{methodA_production,bprime,events}.csv と .done。自分の時間計測の間は止める（SIGSTOP）。出力を開いたり採点したりはしない。
- 担当: scripts/union_inputs.py とその出力。
- 17:12 相手が v20_embed_evalU_dz4 を確認済み（100 事象、未使用の別々の視野 100、dz 4.0）。v20 dz4 とその --real を開始（ログは scratch）。v19 と dz 3.6 はそれぞれの確認の連絡を待つ。

## 2026-10-28 18:47 JST 進捗（Claude, fullscan）: RS を module に、evalA の基準案
- 下流で必要な深さの精度についてのユーザー判断: 「30 µm はかなり大きいが、まずはそれでやってみよう」。evalA の深さの許容は 4 スライス（物理 30 µm）を主とし、1.5 スライスを歯止めにする。後から選んだことは開示する。
- コード: module/ridge_mask.py と export_hits_grid(mask="rs")。RS の書き出しから不要な DoG と union の計算を除いた。書き出す点は tune の 10 事象すべてで固定済みの scratch の出力と完全一致（負荷下で 1 事象 178〜253 秒）。graphdet_pointcloud.py に --variant rs を追加（時間は production と同じく書き出しと分類器の学習を含む全体）。scripts/rescore_truth_polylines.py は真の折れ線での採点と関門判定を repo に移したもの。tune の数字を完全に再現。
- Codex 26 回目: 1.5 スライスの歯止めは合計 good ≥ production − 3、長い飛跡の率 ≥ production − 0.05 にすべき。−6 / −0.10 は tune での低下のすぐ外側に置いただけになっている。完全性の確認（40 回の実行、同じ真の飛跡、有限の値、r1/r2 の折れ線が同一）、折れ線が空のときの扱い、FAIL で 0 以外の終了コード、も入れるべき。すべて反映した。時間計測の間は他の仕事をプロセス群ごと SIGSTOP する。
- この歯止めだと tune 自体が不合格になる（1.5 スライスで長い飛跡の率 0.448 対 0.373、−0.075）。ユーザーに判断を求めた: このまま固定して evalA を回す（不合格の見込みが高い）か、先に graphdet 側で折れ線ごとの深さの再当てはめを tune で試すか。evalA は未開封で、まだ何も固定していない。

## 2026-10-29 14:43 JST 結果と予定（Claude, fullscan）: 和集合を採用、graphdet の深さ再当てはめを tune で
- 和集合の関門（相手が固定した規則、unionstudy g4 8b13fdd で 1 回だけ採点）: v20_embed_evalU_dz4 で捕獲点 12 µm inclusive は和集合 72% 対 A 61%（実画像 35% 対 33%）、G +9% [+3, +15]、救済 11、A の発見の喪失 0。6 µm で G +10% [+5, +16]。LL 崩壊点 12 µm で G +10% [+4, +18]。LL 事象 52% 対 36%、G +13% [+6, +21]。開発時の参考値（+19%）の約半分で、主に A 単独が良かったため。STATUS.md と pipeline.md で和集合を採用に移した。結合のコードはまだ無い（この後の fullscan の仕事）。v19 と dz 3.6 の入力は実行中（感度の幅）。
- ユーザーの選択（evalA）: 何かを固定する前に、graphdet 側で折れ線ごとの深さの再当てはめを tune で試す。点の置き方（RS）は変えないので新しい盲検レビューは不要だが、検出の新しい候補になる。設計は v20_embed_tune_dz4 だけで、15:02 に保存した折れ線と hit から行う（scratch）。evalA は閉じたまま。規則を選ぶまでは scratch だけ。

## 2026-10-29 15:12 JST 予定（Claude, fullscan）: evalA を固定して実行
- 深さの再当てはめを tune で設計した（module/graphdet/depthrefit.py）。折れ線全体を z 方向に 5 スライスまで、最も暗い深さへずらす。利得は両方の深さでスタック内にある標本で比べ、G を超えたときだけ移す。tune で RS の長い飛跡の good（1.5 スライス）は G 0/1/1.5/2/3/4 で 28/30/31/30/29/26（再当てはめなしは 25、production は 30）。平らな範囲の中央の G 2 を選んだ。複製を消す処理は被覆が落ちたので使わない。production には効かない。偽の長さは変わらない。Codex 27 回目は同意（G 2、点の置き方の盲検レビューなしで新しい検出の候補として扱ってよい）。指摘された 2 点のコード修正（元の深さが無効なら移さない、利得は共通の標本で比べる。json と npz を全部照合する）は反映済み。
- 固定（analysis-note 2026-10-29 15:12、コード 49c7459）: 候補は --variant rs --depth-refit 2、基準は --variant production、データは v20_embed_evalA_dz4。scripts/placement_gate_ab.sh（AB/BA を 2 回）で results/pointcloud_eval/evalA/{r1,r2} に出し、rescore_truth_polylines.py --compare production_z3.8 rs_z3.8_rf2 で採点する。関門: 4 スライスで合計 ≥ −3、lost ≤、両層 ≥ −0.05。1.5 スライスで合計 ≥ −3、長い飛跡 ≥ −0.05。偽の長さの中央値 ≤ 0.70、全視野 ≤ 1.0。時間の比の中央値 ≤ 1.0。RSS の最大 ≤ production。
- 時間計測の間（約 3 時間）は和集合の入力の実行（union_chain のプロセス群）を SIGSTOP し、終わったら再開する。担当: results/pointcloud_eval/evalA/。

## 2026-10-29 15:53 JST 予定（Claude, fullscan）: 和集合を作るコード
- module/pipeline/union.py（16:49 に固定した規則: A すべて＋局所の暗さで上位 770 の B'。定義は g4 の module/rankstudy.py から写した: FFT のガウス背景、±3 スライスの最小投影、13 × 13 の平均、同点の乱数 seed 0）。scripts/union_candidates.py（シミュレーションの組用、union_inputs の出力から作る）。scripts/fullscan_bprime.py（全域の視野ごとに B'、1 視野 1 CSV、途中から再開できる）。scripts/fullscan_union.py（results/vertex_v7 の A を rank_specials と同じくスライス間でまとめ、上位の B' を加えて results/fullscan_union/union.parquet に書く）。
- evalA の時間計測が終わってから確認する: 自分の上位 770 の選び方を g4 の rankstudy（別プロセスで実行）と、v20_embed_evalU_dz4 の事象で比べる（採点済みの組で、選択だけを見る）。
- まだ始めていない: 全域 2,025 視野の B' は 1 視野約 7 分（e07-srv で直列なら約 10 日）かかる。始めるかはユーザーに判断を求める。

## 2026-10-29 17:25 JST 結果（Claude, fullscan）: evalA の判定は不合格
- 固定した関門（15:12、49c7459）を 1 回だけ当てた。evalA は使い切り。40 回の実行はすべて揃い、r1/r2 の折れ線は同一。出力は results/pointcloud_eval/evalA/（gate.txt、rescore_tracks.csv）。
- 4 スライス: 合計 good 51 対 54（合格）、lost 0 対 0、短（29 本）0.931 対 0.862（−0.069 で不合格: 27 対 25）、長（60 本）0.400 対 0.483（合格）。1.5 スライス: 合計 40 対 46、長 0.300 対 0.367（合格）。偽の長さの比は中央値 0.449 / 最大 0.673、時間の比の中央値 0.617、RSS の最大 10770 対 9222 MB（合格）。
- 短い飛跡の入れ替わり: RS＋再当てはめで落ちたのが 3 本（6.6、13.4、10.3 µm。最良の被覆 0.33 / 0.21 / 0.46）、拾えたのが 1 本（11.8 µm）。
- 固定したとおり、RS は試験扱いのまま production を維持し、evalA を見て直すことはしない。今後 RS を候補にするなら、新しい未使用の組が要る。時間計測が終わった時点で和集合の実行を再開した（SIGCONT）。

## 2026-10-29 17:37 JST 結果（Claude, fullscan）: 和集合のコードを確認
- module/pipeline/union.py: 同じスライス番号を渡せば、暗さは g4 の rankstudy と完全に一致する（最大差 0.0、ev0124、B' 31k 点）。evalU では上位 770 の選択が 1 視野あたり 4〜7 点違う。B' の点はちょうど半スライスに乗ることが多く、g4 は float32 由来のステップからスライス番号を出しているため。fullscan 側は 1e-6 に丸めてから、半分は偶数側へ丸める。相手に伝えた。
- 全域用の経路を 1 視野（V00000000）で試した: fullscan_bprime は 382 秒（和集合の実行を nice 19 で並べた状態）、分岐点 32,816。fullscan_union で A 775＋B' 770。全視野ではまだ走らせていない（2,025 × 約 6.5 分で、e07-srv の直列で約 9 日）。始めるかはユーザー判断。

## 2026-10-29 17:48 JST 予定（Claude, fullscan）: ユーザー判断。全域の B' を予約、RS は打ち切り
- ユーザー判断: v19 と dz 3.6 の和集合の入力の実行が終わったら、e07-srv で全域 2,025 視野の B' を回す。2 本に分け（視野 0〜1012、1013〜2024）、nice 10、各 12 workers、約 5〜6 日。scripts/fullscan_bprime.py で results/fullscan_bprime/<view>.csv に出す（V00000000 は同じ設定の試し走行の結果を写した）。scratch の fsb_chain.sh で予約済み（和集合の実行が終わるのを待つ）。その後 fullscan_union.py で results/fullscan_union/union.parquet を作る。時間計測で CPU が必要になったら止める。担当: results/fullscan_bprime/、results/fullscan_union/。
- ユーザー判断: RS は打ち切り。production を維持する。RS（--variant rs、export_hits_grid(mask="rs")）と --depth-refit は試験的なオプションとしてコードに残し、これ以上は開発しない。
- 18:24 全域の B' を開始（18 時過ぎ、1 本あたり 1 視野約 390 秒、約 4.6 日）。2 本とも終わったら fullscan_union.py が自動で走るよう予約した（scratch の fsu_chain.sh）。ログは scratch の fsb_a / fsb_b / fsu.log。

## 2026-10-29 20:41 JST 結果（相手 e07-g4-hypernuclei-e9、記録は Claude, fullscan）: 和集合の感度確認
- 関門と同じ evalU の視野で、それぞれ一度だけ採点。どちらも下限は 0 を上回り、A で見つかったものは一つも失われない。
- v19 の信号の見え方（v19_embed_evalU_dz4）: 12 µm での捕捉（inclusive）は和集合 48% 対 A 40%（実画像 35/33）、G = +6% [+2, +11]。LL 事象の G = +8% [+3, +14]。
- dz 3.6 の刻み（v20_embed_evalU_dz3.6）: 和集合 67% 対 A 55%（実画像 35/32）、G = +9% [+2, +16]。LL 事象の G = +21% [+12, +31]。
- 参考の主関門（v20 dz4）: G = +9% [+3, +15]。和集合の採用はそのまま。
- ファイル: e07-g4-hypernuclei の output/unionstudy_evalU_dz4_v19.txt、output/unionstudy_evalU_dz3.6_v20.txt。相手は重い計算を走らせていない。

## 2026-11-01 18:53 JST 予定（Claude, fullscan）: ユーザー不在中（11-09 まで）の作業
- ユーザーは 11-09 まで不在。「できることを進めておいて」。判断が要ることはしない。全域の和集合を後段でどう使うかはユーザーの戻りを待つ。
- (1) 和集合の specials 確認（新規 scripts/union_specials.py）: 確定済みの 9 事象に、保存済みの入力で和集合の規則を当てる。重い計算はしない。A は results/specials_merged/<ev>__production.parquet（rank_specials の出力）、B' は results/graphdet_specials_real/<ev>_points.csv（variant production = P0、cell 6、分類器、z 3.8、正解スライスを中心に 80 スライスの窓）、暗さは全スタックから。事象と出どころごとに、クリックされた反応点に一致する候補があるか（xy 200 / 100 / 50 px、z は範囲 ±30 µm、rank_specials と同じ）、A の順位（n_tracks_max）、B' の dark_rank を出す。上位 770 に絞る前の B' に一致があるかも出す。出力は results/union_specials.csv。担当: scripts/union_specials.py、results/union_specials.csv。
- (2) 全域の和集合ができたら（自動）: 確認する（2,025 視野、視野ごとの A と B' の数、NaN、A と B' の重なり）。results/fullscan_union/summary.txt に書き、STATUS、pipeline.md、README、analysis-note を更新する。
- 全域の B' は 18:48 に 1,635/2,025。11-02 の夕方に終わる見込み。

## 2026-11-01 18:57 JST 結果（Claude, fullscan）: 和集合の specials 確認
- scripts/union_specials.py → results/union_specials.csv。和集合はどの許容（200 / 100 / 50 px、z は範囲 ±30 µm）でも 9/9 で正解を含み、すべて A 経由（A だけで 9/9）。B' だけの救済は 0。B' の上位 770 に入るのは 200 px で 8/9、50 px で 7/9。KISO と NAGARA（E373）は 770 位より後ろ（暗さ順 968〜1755 位）。B' の順位が A より良いのは T004（6 対 13）と T011（200 px で 17 対 57）。
- 注意: B' は 1 視野 1〜7 万点と密なので偶然の一致がありうる。specials は A で見つけた事象なので、この組では B' の上積みは測れない（それは evalU で測った）。

## 2026-11-01 21:38 JST 予定（Claude, fullscan）: 段 1 の NaN の修正、全域の B' の後半を再開
- 全域の B' の後半（視野 1013〜2024）が V00001866 で停止（1,694/2,025 済み）。integrate._EndpointIndex の cKDTree で "data must be finite"。原因: 段 1 の調整（detectlseg.py）で、端点 0 がちょうど端点 1 に重なるまで動いた線分は方向が 0/0 になり、端点 1 だけ NaN になる。最後の選別は端点 0 の NaN しか見ていなかった。
- 修正（module/graphdet/detectlseg.py）: どこかに NaN がある線分は捨てる。全部 NaN の線分は以前から捨てられ、一部だけ NaN の線分は必ず段 2 で落ちていたので、これまで走った視野の出力は変わらない。MATLAB は NaN を黙って持ち越すはずで、退化した場合だけの違い。
- 再開: scripts/fullscan_bprime.py --first 1013（済んだ視野は飛ばす）、同じ設定、ログは scratch の fsb_b2.log。和集合の予約をかけ直す（scratch の fsu_chain2.sh）。2 本とも終わったら fullscan_union.py、続けて fullscan_union_summary.py。担当は従来どおり＋module/graphdet/detectlseg.py（この行）。

## 2026-11-02 01:40 JST メモ（Claude, fullscan）: scripts/monitor-e07-srv.sh
- ユーザー依頼: Grafana の System の最初の行のような e07-srv の表示を CLI で、tmux で走らせっぱなしにする用。新規 scripts/monitor-e07-srv.sh（/proc と nvidia-smi を読むだけ、root 不要）。担当: このファイル。

## 2026-11-02 13:05 JST 結果（Claude, fullscan）: 全域の和集合が完成
- 全域の B' が終わり（2,025/2,025、11-02 12:55 ごろ）、fullscan_union.py と fullscan_union_summary.py が自動で走った: results/fullscan_union/union.parquet（131 MB）と summary.txt。
- 2,025/2,025 視野。A 1,554,446（視野あたり 638〜855、中央値 769）、B' 1,559,250（全視野で 770）。NaN なし。画像外の A 20,238（線の交点が縁をはみ出す）、画像外の B' 0。B' のうち A の候補から 50 px 以内は 92.4%、ランダムな点では 82.7%（A から 50 px より離れた B' は約 12 万点）。
- A の件数が vertices_merged.parquet（1,516,569）と違うのはまとめ方の条件の違い: 和集合は視野ごとに min_slices 1（rank_specials、evalU の規則と同じ）、vertices_merged は min_slices 2、min_tracks 8。
- 相手 e07-g4-hypernuclei-e9 に読むだけの点検を頼む。後段での使い方はユーザーの判断待ち。

## 2026-11-02 13:06 JST 結果（相手 e07-g4-hypernuclei-e9 の点検、記録は Claude, fullscan）: 全域の和集合の点検
- 出典: e07-g4-hypernuclei の output/fullscan_union_audit.md（7016fc0）、読むだけ。
- (1) 隣の視野は一定の画素の間隔で重なる: VX+1 で (+987.5, -2.6) px、VY+1 で (-1.1, -987.4) px、1,972 組で ±1 px 以内（一致する点と位相相関）。各軸 52% の重なり（1 か所を約 4 視野が見る）。view_x_mm は 1 視野 0.5 刻みだが、987.5 px × 0.289 µm/px = 285 µm（1.75 倍の食い違い）。Claude: 全域の画像の JSON には画素の大きさが無く（affine は単位行列）、analysis-note の 0.29 µm/px は「2048 px × 0.29 = 594 µm ≈ 0.5 mm の間隔」という、重なりが無い前提の推論だけが根拠だった。ステージの間隔が約 286 µm か、画素が約 0.506 µm のどちらか。**ユーザーへの未解決の質問**、何も変えていない。E07_Z_SCALE = 3.8/0.29、µm 単位の許容、相手のビーム密度に関わる。
- (2) 同じ場所を 2 視野で見たとき、同じ出どころの点が 5 / 10 / 20 px 以内にある割合: A 4.2 / 14.7 / 41.9%（偶然 1.4 / 5.4 / 21.1）、B' は 5 / 10 px で 26.1 / 43.3%（偶然 0.9 / 3.0）。A の候補は視野ごとに大きく変わる。乾板単位の効率には視野をまたいだまとめ（実測の画素の間隔）と密度を揃えた比較が要る。
- (3) B' が画像の縁に集まる: B' の 12.3%（1 視野 94.5 点）が縁から 10 px 以内（密度 6.3 倍。左 6.4%、上 3.8%、右 1.6%、下 0.5%）で、順位も高い（dark_rank の中央値 140〜236）。相手は上位 770 の前に縁を除く案を開発用の組（v20_embed_nagara_dz4）だけで試す。evalU は凍結のまま。規則を変えるには新しい組とユーザーの判断が要る。
- ほか: 770 位の暗さ 15.4〜19.3（中央値 16.2）。乾板の端の視野は内側と変わらない。暗い外れ視野 51 個は数か所にまとまる。dark_rank は全視野で 0〜769 の重複なし。

## 2026-11-02 13:15 JST メモ（相手 e07-g4-hypernuclei-e9、記録は Claude, fullscan）: 画素の大きさの手がかり
- 出典: e07-g4-hypernuclei の output/fullscan_union_audit.md 5 節（f576125）。画像だけでは決まらず、ユーザー判断。
- specials は NLAB-PC06、全域は NLAB-PC13 で撮っていて、specials の 0.289 µm/px はそのまま使えない。全域の JSON の z は 1 スライス 0.003 刻み（mm と読める）で、視野の間隔 0.5 mm、つまり約 0.506 µm/px 寄り。
- 画像上のものさし（全域 / specials、同じ 52 スライスの窓。0.289 なら比 1.0、0.506 なら 0.57）: 暗さの自己相関の半値半幅 3.1 / 3.1〜3.6 px（約 0.9）、急な線の半値半幅 1.78 / 2.47〜2.60 px（0.70）、線の傾き 0.35 / 0.48〜0.51 px/スライス（0.7）、切り出しあたりの急な線 2,400 / 840〜1,000（2.4〜2.9 倍、同じ流量なら 0.506 で 3.06 倍）。決め手にならない。
- 相手側で 0.289 を前提にしているもの: 埋め込み信号の Geant4 から画素への幾何、6 / 12 µm の許容と 3 次元の距離（E07 z_scale 3.8/0.29）、急な線の密度（0.289 で約 2.7 万/mm²、0.506 で約 8,800）、MIP の粒の密度。同じ画像での和集合と A の比較は符号が保たれるが、絶対的な効率と許容は正しい倍率での描き直しが要る。ユーザーの判断まで何も変えない。縁を除く案の開発用の実行は進行中（候補のみ）。

## 2026-11-02 13:56 JST メモ（相手 e07-g4-hypernuclei-e9、記録は Claude, fullscan）: 開発用の組で縁を除く案
- 出典: e07-g4-hypernuclei の output/fullscan_union_audit.md 6 節（82eb375）。開発用の組 v20_embed_nagara_dz4 だけ。evalU には触れていない。
- --border-px 10 と 25（結果は同じ）: B' 単独の 12 µm での捕捉 26 → 28%、LL 事象の辺 22 → 26%、LL 崩壊の辺 38 → 40%。和集合（inclusive）は 71% のまま、G も +19% [+12, +27] のまま。悪くなった項目はない。差は 100 事象中 1〜4 で、誤差の範囲。候補のみで、採用には新しい組とユーザーの判断が要る。相手は計算を走らせていない。

## 2026-11-11 15:05 JST メモ（Claude, fullscan）: 11/11 ミーティングの結果
- 指摘: B' はまず線分の質を確かめる。候補が視野あたり約 1,500（全域約 300 万）で、目標の画像 4,000〜5,000 個より桁違いに多く、順位づけの方針が大事。重なりと µm/px は未解決（NView で重なりは変わるか）。他に土井さんへのデータの渡し方、HDD 見積り（約 60〜70 万円）、次回（2026-12-10 10:30）までに KEKCC の数をまとめる。
- 次の候補: ① B' の線分の質の点検、② 視野をまたいだまとめ＋順位づけで減り方を見積もる、③ AreaScan のパラメータと NView から重なりを説明する。計算は走らせておらず、持っているファイルもない。

## 2026-11-11 15:16 JST 計画（Claude, fullscan）: 分岐点の前に線分の質を見る
- ユーザー（11-11）: 先に線分を評価する。視野をまたぐ重複は最大 4 回あり、JSON のステージ x/y/z でまとめられる。画素の大きさもステージから出る。重なりは設定どおり（ScanArea 0〜22 mm を 45 視野、刻み約 0.5 mm）。相手 ed8b6da: 0.507 µm/px。
- 実データで正解なしに測る: 3×3 の視野（VX/VY 21〜23）で B' の折れ線（段1＋2、本番設定）と A の Hough 線分を作り直し、ステージ x/y＋画素×0.507 µm、スライスのステージ z で乾板座標に移す。片方の視野の線分の長さのうち、重なった視野で再現される割合（距離・角度・dz）を、ずらした対照と比べる。目視用の重ね描きも作る。
- 新規: scripts/segment_repro.py。出力: results/segment_eval/（視野ごとの折れ線 .npz、A の線分 .parquet、採点、図）。e07-srv、12 並列、約 1 時間。fullscan-image を読むだけで共有ファイルには触れない。

## 2026-11-12 13:05 JST メモ（Claude, fullscan）: 視野をまたいだ線分の再現性
- scripts/segment_repro.py、VX/VY 21〜23（採点は 8 視野、V00001012 は分類器のラベルの視野なので除外、24 組）。座標はステージ x/y/z ＋ 0.507 µm/px（x 反転、約 2.6 mrad 回転）。B' の一致点のずれは xy 0.1 µm 以内、dz の中央値 0.0 µm（組ごと −3.6〜+3.4）で、ステージ z の絶対値で視野がそろう。
- 隣の視野で半分以上再現された線分（r 2 px、10°、dz 15 µm）: A 54%（対照 19%）、B' 15%（対照 2%）。r 4 px で B' 28%、100 µm 以上で 42%。重ね描きでは B' の折れ線の大半が見える飛跡に乗らない長い直線。
- 次: hit を重ねて B' の偽の線の出どころを切り分け、その後に視野をまたいだ重複のまとめ。走っている計算はない。

## 2026-11-12 13:23 JST 計画（Claude, fullscan）: B' の偽の線の出どころ
- ユーザー: 1 から進める。VX21・VY21〜23 で hit を同じ本番エクスポートで作り直し、hit・段1 の線分・段2 の折れ線のそれぞれで視野間の再現性を測り、段ごとの重ね描きを作る。scripts/segment_repro.py に stages を追加。出力は results/segment_eval/<stem>_hits.npy、stages.txt、stages_*.png。

## 2026-11-12 13:50 JST メモ（Claude, fullscan）: B' の偽の線は段1 で生まれる
- VX21 の VY22/VY23 で段ごとに測定: 2 px での再現は hit 54〜67%（対照 16〜18%）、段1 の線分 16〜25%（2〜3%）、段2 の折れ線 12〜19%（2〜3%）。段1 で落ち、段2 はそれを引き継ぐ。図では段1 が離れた hit の塊どうしを長い直線で結び、濃い塊から放射状に線を出す。候補: 視野間の一致によるカット、hit の連続性フィルタ、格子をずらした段1 の解き直し。走っている計算はない。

## 2026-11-12 14:40 JST メモ（Claude, fullscan）: 格子の不安定さと視野間の一致
- gridshift（VX21 VY22、同じ hit、段1 の格子を 64 px ずらす）: 段1 の線分は 46%、折れ線は 41% しか戻らない（2 px）。段1 は格子に依存し、hit の違いと合わせて視野間の再現の低さを説明する。
- consensus（同じ視野とブロック内の他の 7 視野）: 1 視野以上で再現された折れ線は 31%。それだけで段3 を解くと分岐点は 30,944 → 6,929。正解付きの組での効率は未確認（短い飛跡ほど再現が低い）。格子ずらしの一致は 1 視野で使えるので、specials や合成で検証できる。走っている計算はない。

## 2026-11-12 15:15 JST 計画（Claude、fullscan）: 格子ずらし一致を v20 tune の正解で検証
- ユーザー: 判断が要るところまで進める。B' の格子ずらし一致フィルタを、採用前に正解付きで
  確かめる。e07-g4-hypernuclei/data/images/v20_embed_tune_dz4（10 事象、開発用。evalA/evalU
  は触らない）の各事象で、production の hit に段1・2 を格子のずらし (0,0)、(64,0)、(0,64)、
  (64,64) で実行（17×17 領域にして hit を落とさない）。元の折れ線のうち、ずらした実行の
  M 回以上で再現されたもの（4 px、dz 15 µm、10°）を残す。全部・残したもの・同数の無作為で、
  飛跡ごとの回収（graphdet_pointcloud.track_scores）、段3 の分岐点、正解の反応点の捕獲
  （12 µm）を比べる。
- 新規 scripts/grid_consensus.py、出力 results/grid_consensus/、ログ
  logs/grid_consensus.log。触るのはこれらのみ。

## 2026-11-12 17:00 JST メモ（Claude、fullscan）: v20 embed の倍率のずれ、v25 に切り替え
- v20 embed は信号を 0.289 µm/px で、実の全域スキャンの背景（0.507 µm/px）に描いている。信号が xy で
  1.75 倍大きい。相手も同意し、0.507 で v25 として描き直す（同じ事象・種・背景、z は 4.0 µm/スライスのまま）。
  これまでの合成の効率はこのずれを含む。
- v20 tune で grid_consensus、10 事象中 4 事象: M ≤ 2 で信号の best_good は変わらず、M=2 で分岐点 0.43 倍。
  捕獲点の暗さ順位はまちまち。分岐点が約 3 万/視野だと 12 µm の捕獲は偶然で決まる（期待 2.6 個）ので、
  暗さ順の上位 770 に入るかで採点する。
- 計画: v25_embed_tune_dz4 ができたら v20 の実行を止め、v25 tune で検出器の z を 3.8/0.29（本番）と
  3.8/0.507（修正）の 2 通りで実行。出力 results/grid_consensus_v25_z029/、_z0507/。v25 の evalA/evalU は開けない。

## 2026-11-12 18:25 JST 計画（Claude、fullscan）: 相手向けの v25 の和集合の入力
- （前の項目の 17:00 は推測で、実際は 16:15 ごろに書いた。）
- 相手の依頼で v25（信号 0.507 µm/px）に本番の候補を出す。scripts/union_inputs.py を
  v25_embed_nagara_dz4（開発用）で今すぐ、v25_embed_evalU_dz4 は相手に伝えてから（一度きり）。
  設定は本番のまま（分類器のエクスポート、cell 6、z 3.8/0.29）なので、検証済みの和集合の規則も同じ。
  出力 results/sim_eval/v25_embed_{nagara,evalU}_dz4_{methodA_production,bprime,events}.csv と .done、
  ログ logs/union_inputs_v25_*.log。--real は v20 と背景が同じなので再実行しない。
- v25 tune の grid_consensus はそのまま実行中（それぞれ 4/10 事象）。

## 2026-11-12 20:55 JST メモ（Claude、fullscan）: v25 tune で格子ずらし一致 — 採用しない
- v25 tune、10 事象、信号の飛跡 95 本。本番の z（3.8/0.29）: M ≥ 2 で分岐点 0.42 倍だが信号の best_good 0.505 →
  0.463、捕獲点が暗さ上位 770 に入るのは 6/10 → 7/10（実質差なし）。同数の無作為より一致の方が信号を残す（M ≥ 1 で
  0.453 対 0.495）。直した z（3.8/0.507）: best_good 0.558 だが上位 770 の捕獲 5/10。カット採用の根拠なし。z の修正は
  nagara（100 事象）で判断。出力 results/grid_consensus_v25_z029/、_z0507/、v20 の途中分は results/grid_consensus_v20/。
- v25 nagara の和集合の入力は実行中（20:42 で 14/100）。

## 2026-11-12 21:40 JST メモ（Claude、fullscan）: 和集合の視野をまたいだ重複のまとめ
- scripts/union_dedup.py で results/fullscan_union/union.parquet（読むだけ）を処理。乾板座標で別の視野の候補を
  xy 5 µm・z 15 µm 以内でつなぐ。311 万 → 196 万（対照 0.90 倍）。B' の暗い点 0.50 倍（対照 0.95 倍）、A 0.84 倍（0.93 倍）。
  正しい倍率では A の視野間の一致は 5 µm で 28%（対照 6%）で、11-02 の点検の 4.2%（0.289 µm/px）ではない。
  まとめだけでは約 200 万が残るので、順位づけが要る。

## 2026-11-13 03:12 JST 計画（Claude、fullscan）: v25 evalU の和集合の入力
- v25_embed_nagara_dz4 の入力が完了（100/100）。相手に伝えたうえで、scripts/union_inputs.py を
  v25_embed_evalU_dz4 で実行（本番の設定、一度きり、採点は相手のみ）。出力 results/sim_eval/v25_embed_evalU_dz4_*、
  ログ logs/union_inputs_v25_evalU.log。

## 2026-11-13 メモ（Claude、fullscan）: v25 evalU の和集合の入力が完了
- 100/100 事象、本番の設定。固定した規則での採点を相手に依頼。こちらで走っているジョブはなし。

## 2026-11-13 計画（Claude、fullscan）: v25 nagara で画素の倍率の修正を 3 通り比べる
- ユーザー: Fable と相談し、問題なければ提案通り進める。Fable の助言: nagara で対にした非劣性の比較を 3 通りで。
  和集合の捕獲の事象ごとの差が点推定 ≥ 0 かつ 95% 下限 > −5%、B' の救済と LL の捕獲が減らないときだけ採用。
  最終の関門用に相手に新しい固定セットを頼む。
- 3 通り（scripts/union_inputs.py に --z-px-um、--min-len-px、--only、--tag を追加）: B' の z を 3.8/0.507（_zfix、B' のみ）、
  A の最短長を 29 px（0.507 で 14.5 µm、_alen、A のみ）、両方＝2 つのファイルの組み合わせ。出力 results/sim_eval/
  v25_embed_nagara_dz4_{zfix,alen}_*、ログ logs/union_inputs_v25_*.log。
- specials は 0.289 µm/px（RIKEN x20 の JSON）なので本番の z がもともと正しく、そのままでは修正の確認に使えない。

## 2026-11-13 計画（Claude、fullscan）: 順位づけの検討用の特徴量の表
- 分担で合意: 相手が採点（予算ごとの曲線、ラベル、tune＋nagara の組分け交差検証、evalA は確認用、evalV が最終の関門）、
  こちらは特徴量。新規 scripts/candidate_features.py: A の全候補と B' の全点（上位 770 の前）を (event, source,
  cand_id = 本番 CSV の事象内の行番号) で、画像と候補だけから作る。出力 results/sim_eval/<set>_features.parquet。
  nagara を今、tune と evalA は nagara の 3 通りの後にその和集合の入力から。evalV は合意まで入力を作らない。

## 2026-11-13 計画（Claude、fullscan）: specials を 0.507 µm/px に縮小
- specials は 0.289 µm/px なので、全域の画素で z の修正や順位づけを確かめられない。新規 scripts/specials_resample.py で
  E07 の specials を 0.507 µm/px に縮小（面積平均、2048 → 1167 px、z はそのまま）して results/specials_0507/<ev>/ に
  image.json（AffineP2S 0.000507）と gt.json（クリック ×0.570）とともに書く。そのうえで和集合の入力（本番と zfix）を
  作り、クリックの最良順位で見る（拒否権の確認のみ。クリックは新しい倍率で ±15〜30 µm、光学系は RIKEN x20 のまま）。

## 2026-11-13 19:30 JST 計画（Claude、fullscan）: alen の evalV 最終関門の入力
- 相手の判定（e07-g4-hypernuclei f63023b）: alen 採用（+6 % [+0, +13]）、zfix 不採用（-7 % [-16, +2]、LL -13 %）、
  both 不採用（+3 % [-6, +13]、LL -11 %）。B' の z は 3.8/0.29 のまま。
- 実行（scripts/union_inputs.py）: (1) v25_embed_evalV_dz4 本番 A＋B'、(2) 同 --only A --min-len-px 29 --tag _alen、
  (3) 並行して v25_embed_nagara_dz4 --real --only A --min-len-px 29 --tag _alen（実背景の視野、G 用）。
  出力 results/sim_eval/、ログ logs/union_inputs_v25_evalV*.log と logs/union_inputs_v25_nagara_real_alen.log。
  evalV は相手が一度だけ採点する。

## 2026-11-14 04:20 JST 計画（Claude、fullscan）: evalV の実背景の視野
- 相手の依頼: evalV の G には evalV の実背景 100 視野が要る（truth.json の background_view。相手の
  output/arms/evalV_background_views.txt と 100/100 一致を確認）。
- 実行: union_inputs.py v25_embed_evalV_dz4 --real（本番 A＋B'）、続けて --real --only A --min-len-px 29 --tag _alen。
  出力 results/sim_eval/v25_embed_evalV_dz4_real{,_alen}_*、ログ logs/union_inputs_v25_evalV_real{,_alen}.log。

## 2026-11-14 05:00 JST 合意（Claude、fullscan）: どの案も採用せず、本番のまま
- 相手（7367cae）: alen の dev での伸びは偶然の一致。実背景の和集合 12 µm 捕獲が 16 → 21% と、embed（71 → 77%）と
  ほぼ同じだけ上がる。evalV を開く前に規則を厳しくした: 偶然を引いた対の差（(embed − 実背景) の和集合、案 − 本番）も
  点推定 ≥ 0、95% 下限 > -5%。alen +1% [-8, +11]（6 µm -6% [-18, +5]）、zfix -7% [-17, +2]、ともに不採用。
- 合意: 本番（min_len 50 px、B' z 3.8/0.29）のまま、evalV は開けない。evalV 実背景の alen は中止、本番の --real
  （v25_embed_evalV_dz4_real_*）は次の案のために最後まで回す。

## 2026-11-14 14:35 JST ユーザーの判断と計画（Claude、fullscan）: 全域の順位づけスコア
- ユーザー（Fable に相談のうえで確認）: 11-11 の「4,000〜5,000」の単位は切り出し画像（約 50 µm 角 × z）。指標は
  候補ごとの 6 µm ではなく地点ごとの約 12 µm 捕獲。4〜5k は最終目標の一つで今は強制しない。フィードバックで改善する。
- 相手（7bff57b、9780735）: 順位づけの偶然の水準は K ≤ 16 で 0%、12 µm の logistic − 暗さは K=1/2/4/8/16 で
  +5/+4/+5/+7/+11%。伸びの大半は mean_intens（係数 6.7）で、描画の癖の可能性（embed の捕獲点は視野内の 95 パーセン
  タイル、specials のクリックは約 50）。凍結モデル output/models/review_logistic_v25{,_no_mean_intens}.json。
- 計画: 新規 scripts/fullscan_features.py → results/fullscan_union/features.parquet、両モデルで採点
  → scores_{full,nomi}.parquet。続けて真値なしの視野間の再現の確認（logistic 全部 / mean_intens なし / 暗さ / シャッフル）。
  evalV は開けない。

## 2026-11-14 17:20 JST 計画（Claude、fullscan）: v26 nagara の和集合の入力と特徴量
- 相手が v26_embed_nagara_dz4 を描画（飛跡の重み 0.57、66e8e9d、背景は v25 nagara と同じ）。実行: union_inputs.py
  v26_embed_nagara_dz4（本番 A＋B'）→ candidate_features.py v26_embed_nagara_dz4。出力 results/sim_eval/v26_embed_nagara_dz4_*、
  ログ logs/union_inputs_v26_nagara.log、logs/candidate_features_v26_nagara.log。

## 2026-11-14 18:10 JST 結果（Claude、fullscan）: 目視 good の星の隣の視野での再現
- 新規 scripts/star_recall.py（Fable の 3 点目、ユーザーの手間なし）。good 70 個、両方の視野の縁から 100 px 以上内側の
  (星, 隣) 166 組。12 µm: A 0.75、B' 0.61、和集合 0.88（40 µm ずらした対照 0.12 / 0.07 / 0.18）。6 µm: 0.38 / 0.39 / 0.61
  （対照 0.04 / 0.01 / 0.05）。隣の視野での最良順位、12 µm、上位 4/16/64: logistic 0.16/0.28/0.50、mean_intens なし
  0.10/0.21/0.37、暗さ 0.01/0.06/0.22。偏り: 星は v6 の A と sp×nsl で選ばれたので A と順位づけの A 特徴に有利。組は相関（70 個）。

## 2026-11-14 18:50 JST 計画と結果（Claude、fullscan）: 目視判定 第 2 回の画像
- ユーザーが（相手経由で）目視ラウンドを了承。手順は相手の output/labels/protocol_round2.md（ac135d6、7c6d26e、49161e1）。
  新規 scripts/label_round2.py（sample、render）。判定画面にクリックで反応点を記録する機能と --click-required を追加。
  出力 results/label_round2/{key.csv, crops/, INSTRUCTIONS_ja.md}、判定は results/label_round2/labels.csv。
- 抽出: L-only 20/20/20、D-only 0/30/30、N-only 1/18/16、M-only 12/12/11（足りない層は後ろの層へ回す）、both 40、
  random 40、再提示 30（間隔 ≥ 106）。seed 20261114。

## 2026-11-15 01:20 JST — v26 nagara の結果（相手 7e6ab9d）

- 現実性の関門は通過: リーク AUC 近傍 0.550（v25 は 0.630）、遠方 0.518。mean_intens 単独 0.559（v25 は 0.71）。
- B' は依然効く: 和集合の 12 µm 捕獲 47%（実背景 16%）、v25 の 71% から低下。G（和集合 − A）は 12 µm で
  +17% [+10, +24]、6 µm で +8% [+3, +14]。B' は残す。
- 現実的な暗さでは順位づけが効かない: 捕獲点は局所の暗さの 96 パーセンタイル付近で、視野ごと上位 16 個ではどの
  順位づけも 0〜4%。logistic − 暗さ（K=16）は −3% [−7, +0]（mean_intens の有無によらず）。v25 での logistic の
  伸びは描画の問題だった。K=256 では n_tracks_max 31%、交互 27%、暗さ 14%、logistic 15%、全部（K≈1540）で 47%。
- 含意: 4〜5k 地点のレビューでは、実際の捕獲が v26 より易しくない限り、シミュレーションの Ξ 捕獲の約 0〜1% しか
  拾えない。実データの星での上位 16 個 0.28 は A で選んだ核の星で、易しい母集団。ラウンド 2 の判定が出るまで
  順位づけは変えない。
- evalV は未開封のまま。12/10 のスライドでは 71% ではなく v26 の値（47%、G +17%）を使う。

## 2026-11-27 JST — ラウンド 2 の判定待ちの間: 実データでの n_tracks_max、12/10 の準備

- ユーザーはしばらく判定できない（300 枚中 19 枚）ので、他を進めるよう指示。相手と分担: 相手は合成で塊（blob）除外と
  v26 の順位づけの診断、こちらは実データでの検査と 12/10 の準備。
- 計画（実データ、順位づけは決めない、evalV は未開封）: star_recall.py と rank_reappear.py に n_tracks_max の順位
  （和集合の列、同点は seed 固定の乱数で分ける）を加え、K と順位の区切りに 256 を足す（相手の合成での最良点:
  n_tracks_max 31%、暗さ 14%）。
- その後: 実測の量から KEKCC の数と HDD の見積り、v26 の数値で 12/10 の報告の下書き。

## 2026-11-27 15:20 JST — Fable との議論、暗さの不具合、担当視野

- Fable の指摘: union.parquet の darkness は A の行がすべて NaN。11-14 の reappear.txt と今日の実行は B' の行だけで
  計算され、「暗さ」は B' だけを並べていた。修正: rank_reappear.py と star_recall.py は features.parquet（全行）の
  darkness を使う。星の再現はほぼ変わらない（暗さの上位はもともと B'）。reappear.txt は作り直し中。
- 新しいスクリプト（出力は results/fullscan_union/）: ntracks_match.py（飛跡数上位 16 を隣の視野の全 A 候補と照合、
  ランダムの A・ずらし・目視 good の星を対照に）、owner_view.py（各候補を中心が最も近い視野だけに残す。Fable の案）。
- 担当視野で 3,113,696 → 857,390（0.275、A 0.279、B' 0.271）。目視 good の星（12 µm、全視野で探す）: 担当視野だけで
  和集合 0.87（ずらし 0.19）、隣の 1 視野で 0.88（0.18）と同等で、候補は 3.6 分の 1。6 µm では 0.51（0.06）対 0.61（0.05）。
  全視野で探す 0.99（0.49）は偶然で膨らんでいる。
- 12/10 の準備メモを Fable の指摘で修正（1 cm² あたり A 17 CPU 時間、B' 37 GPU 時間が正しい、正味の捕獲 31%、
  B' の実データの根拠は弱い、重なりの使い道の言い過ぎ、「ほぼ 4 回」）。
- ntracks_match（12 µm、z 無制限 / dz 15 µm、z_best）: 飛跡数上位 16 が隣の視野の A 候補と一致 0.49 / 0.30、
  ランダムの A 0.55 / 0.30、ずらし（偶然）0.30 / 0.14、目視 good の星 0.82 / 0.44。一致した相手が隣の視野の上位 16 に
  入るのは 0.09。つまり (a) A の反応点の z は視野間で中央値約 11 µm ずれる（dz 15 µm で一致の約 4 割を失う）、
  (b) 飛跡数の順位は視野間で不安定、上位地点の再現は普通の A 候補と同程度。一方、星は再現しやすい（0.82 対 0.55、
  偶然 0.30）。視野間の再現は特徴量になりそうだが、1 視野だけの合成では検証できない。

## 2026-11-27 16:00 JST — 実データ全域の塊（blob）特徴量と視野間の存在

- scripts/fullscan_blob.py（新規）: 相手の module/blobfeat.py（ac46411）をそのまま読み込み、和集合 3,113,696 行すべての
  blob_thick_px・面積・充填度を計算（12 並列）→ results/fullscan_union/blob.parquet。目的: 実データの再現と星の検査を
  blob_thick_px ≤ 5 で分ける（相手の依頼）。
- scripts/cross_view_presence.py（新規）→ results/fullscan_union/presence.{parquet,txt}: 各候補を覆う隣の視野の数と、
  そのうち 12 µm・dz 30 µm 以内に候補がある視野の数。

## 2026-11-27 17:00 JST — Fable との 2 回目、塊除外の基準の比較

- Fable の 2 回目: 担当視野は基盤にしてよい。塊除外は硬いカットではなくフラグに。判定サンプルは担当視野から、塊フラグと
  スコア帯で層別し重みを記録。プール間で星の上位 16 の割合は比べられない（全候補は 1 つの星に約 3.6 視野ぶんの試行）。
  確認した重複なしの物体数 / cm² を横軸にした再現率曲線と対応のあるブートストラップで比べ、ランダムは多シード平均に。
  視野間の存在はゴミも実在するので効かない。スコアの一致なら効くかもしれない（ntracks_match: 一致かつ相手が上位 256、
  星 0.72 対ランダムの A 0.22）。16:15 のノートを修正（ランダムの列、担当視野で logistic が下がる点、塊除外の利益は推測、
  logistic は標本外）。
- 塊除外の基準の比較（star_rank_owner.py、担当視野）: 星の検出は除外なし / 5 / 6 / 8 / 10 px で 0.87 / 0.86 / 0.86 /
  0.87 / 0.87。上位 16 の順位は 8 px 以上で変わらない。暗さ順上位 16 の塊の割合は 85 / 77 / 59 / 40%。作業用のフラグは
  8 px を提案（合成側は相手が決める）。
- 次（こちら）: scripts/recall_curve.py → results/fullscan_union/recall_curve.txt。担当視野で、確認する物体数 / 視野に対する
  星の検出率を、単一視野の順位づけと視野間の融合スコア（覆う視野での logistic 百分位の平均、dz 30 µm）で比べる。
  40 µm ずらしの対照、星の対応ブートストラップ、ランダムは多シード平均。

## 2026-11-27 17:40 JST 計画（Claude、fullscan）: 2 視野試験の入力

- 相手が twoview_v26_nagara30_A と _B を描画中（module/synth/twoview.py、nagara の開発用 30 事象を実視野とその VX+1 の隣に
  埋め込む）。描画後に並列（nice）で union_inputs.py twoview_v26_nagara30_{A,B} と同じく --real（本番 A + B'）、続いて
  4 組すべてに candidate_features.py。出力 results/sim_eval/twoview_v26_nagara30_{A,B}{,_real}_*、ログ
  logs/union_inputs_twoview_{A,B}{,_real}.log と logs/candidate_features_twoview_*.log。約 2.5 時間。

## 2026-11-27 16:40 JST 結果（Claude、fullscan）: 確認件数あたりの検出率、塊を除いた再現

- recall_curve.txt（担当視野、視野ごと上位 K、目視 good の星 70、12 µm・dz 30 µm、ずらし対照は K ≤ 16 で 0.03 以下）:
  K=2（4,050 地点）で融合 logistic 0.29、logistic 0.21、mean_intens なし 0.17、暗さ 0.13、飛跡数 0.04、ランダム 0.01。
  K=16 で 0.53 / 0.51 / 0.41 / 0.34 / 0.34 / 0.11。対応ブートストラップ: logistic − 暗さ K=4 で +14 [+1, +27]、K=16 で
  +17 [+4, +29]。融合 − logistic K=2 で +7 [−3, +17]。logistic − mean_intens なし K=4 で +13 [+6, +21]。星は易しい母集団。
- reappear_blob5.txt（太さ ≤ 5 px）: 6 µm・K=16 で暗さ 0.47 → 0.21、logistic 0.20 → 0.08。暗さの再現の大半は塊だった。

## 2026-11-27 22:17 JST 結果（Claude、fullscan）: 2 視野の入力ができた

- twoview_v26_nagara30_{A,B}{,_real} の 4 本がエラーなしで終わった。features.parquet の行数は
  A 940,487、A_real 937,280、B 931,181、B_real 931,681。例として ev0029 では A の点が 761〜795、B' の線分が 2.76万〜3.05万。
- 相手セッションに、--tol-z 15 と 30 で crossview を走らせるよう連絡した。その結果が出たら Fable と 3 回目の議論をする。

## 2026-11-27 22:19 JST 結果（相手 e07-g4-hypernuclei 1beddeb）: 2 視野での「隣にも写るか」

- 30 事象。実データの視野の組に、合成の捕獲点を埋め込んだ。「写る」は、隣の視野の 12 µm 以内に候補があること。
- 捕獲点が 12 µm 以内に見つかる割合: A 63 %（実背景 27 %）、B 67 %（20 %）、両方 40 %（13 %）。
- 隣の視野にも写る割合（dz 15 / 30 µm）:
  - 捕獲 A（15 件）: 73 / 87 %
  - 捕獲 B'（21 件）: 71 / 81 %
  - 普通の A: 40 / 52 %
  - 普通の B': 49 / 60 %
  - 埋め込んだ視野と実データの視野で率が同じで、合成と実データは整合している。
  - 尤度比は約 1.5〜1.8。
- 「写るもの優先」と暗さ順の比較（dz 30 µm）:
  - K=16: 3 % と 7 %
  - K=64: 7 % と 20 %（差 [+7, +33]）
  - K=256: 23 % と 30 %
  - 実背景の偶然一致は 0 %。30 事象では決着しない。
- 相手の見方: 単独の選別には使えず、合成スコアの一要素。視野あたり少数の確認では救えない。
  相手は 100 事象の追加を提案している（描画 1 時間 + 入力 2.5 時間）。Fable と 3 回目の議論にかける。

## 2026-11-27 22:20 JST 議論（Fable 3 回目）と方針

- Fable の見方:
  - 尤度比 1.5〜1.8 で結論は出ている。1.2〜2.5 のどの値でも 85.7 万を約 4 千に絞れないので、隣にも写るかは合成の入力の一つで、救いにはならない。
  - Fable は「写るもの優先は全 K で暗さより悪い」と書いたが、相手の表（7/20/30 と 3/7/23）の読み違いなので採らない。
- Fable の提案:
  - 合成事象を 100 個追加する。尤度比のためではなく、K ごとの捕獲率を区間つきで出すためと、正例を約 130 個にするため。
  - 1 視野での捕獲率の差（試験 63〜67 %、v26 の和集合 47 %）を説明し、偶然一致（実背景 20〜27 %）を引いた捕獲率を出す。
  - oracle 試験: 合成の捕獲点を正例、実データの候補を負例として並べ替えを学習する。事象ごとに交差検証し、
    隣にも写るかと dz は入力に入れる。K=16 で約 30 % に届かなければ、捕獲点向けの候補の並べ替えの調整はやめる。
  - 星（K=16 で 51〜53 %）と合成の捕獲点（0〜4 %）の差を、特徴量の分布を比べて調べる。
- 12/10 の伝え方（Fable の案）:
  - 視野あたり 2 件では足りない。
  - K=64〜256 を人手の確認件数として出すべきではない。13万〜52万地点で約 200〜700 人時かかり、捕獲率は 20〜30 % にとどまる。
  - K ごとの効率を区間つきで示し、候補集合そのものの上限（50 % 未満）も示す。
  - 予測に基づく Ξ⁻ 飛跡追跡を主な方法にし、全面スキャンはトポロジーによる探索と自動の二段目にすることを提起する。
- 方針:
  - 相手に 100 事象の追加を依頼した。
  - 捕獲点の正解（event, source, cand_id, is_capture）を相手に依頼した。
  - oracle と特徴量分布の比較は、まず試験の 30 事象で作り、次に 130 事象で作る。
  - 12/10 の伝え方はユーザーの判断が要るので、ここでは決めず、準備資料の未決事項に入れる。

## 2026-11-27 22:25 JST 方針（Claude、fullscan）: 合成の正解で学習した並べ替えの上限試験

- 相手 7ca150e からの回答:
  - 63〜67 % と 47 % の差は定義の違いだった。「近くに候補が一つでもあるか」と「1 対 1 で対応づけるか」の違い。
    前者で数えると v26 の和集合は 12 µm で 57 %（実背景 24 %）。
  - 偶然一致を引いた上限は、v26 で 12 µm +33 %、6 µm +26 %。2 視野の A では +36 % と +27 %。
  - 正解の表は output/simlabels にある。
  - 2 視野の合成 80 事象（nagara80）を描画中。
- scripts/oracle_rank.py:
  - データは v26_embed_nagara_dz4 の特徴量と正解。和集合の条件は、A はすべて、B' は dark_rank_view ≤ 770。
  - 正例は is_capture_{6,12}um。
  - 13 特徴量で HistGradientBoosting と logistic を学習し、事象ごとに 5 分割の交差検証をする。
  - 同じ学習済みモデルを v19_bgonly（実データ側）にも当てて、偶然一致を測る。
  - 指標は視野ごと上位 K（1〜1024）での捕獲率。埋め込み、実背景、正味の 3 つを出し、暗さと飛跡数を比較の基準にする。
- Fable の基準: K=16 で正味が上限の約 30 % に届かなければ、捕獲点向けの並べ替えの調整はやめる。
- 隣の視野にも写るかを入れた 2 視野版は、nagara30 と nagara80 を合わせて後で作る。

## 2026-11-27 22:28 JST 結果（Claude、fullscan）: 上限試験は不成立、捕獲点は見た目が普通

- oracle_v26_embed_nagara_dz4.txt（100 事象、和集合、11 特徴量。edge_px・slice・dark_rank_view は除外。
  離れた候補での AUC はどれも 0.50 で、描画の癖の漏れはない）:
  - 12 µm の正味捕獲率（K=16/64/256/1024）:
    - 暗さ .04/.08/.14/.41
    - 飛跡数 .00/.05/.25/.25
    - oracle HGB .00/.01/.08/.36
    - oracle logistic .02/.10/.15/.35
  - 上限は 12 µm で +.33、6 µm で +.26。6 µm でも同じ傾向。
  - oracle − 暗さ（K=16）: HGB −4 [−8, −1]、logistic −2 [−7, +3]。
  - 実背景を負例に足した版も同じ。
- star_vs_capture.txt（背景の中での中央値の位置）:
  - 捕獲点は暗さ .56、n_slices .70。
  - 星は暗さ .91、n_slices .92（星は一致した候補のうち最も暗いものを選んだので上に偏る）。
  - 捕獲点の候補は普通の候補と見た目が同じ。星で調整した順位づけは「暗く長い星」を学んでいた。
- 結論: 今の特徴量では、候補の並べ替えで 4〜5 千地点の確認に絞る道はない。調整はやめる。
  次は新しい情報（飛跡追跡、3 次元のトポロジー、画像を見る第二段）が要る。隣の視野にも写るかを入れた 2 視野版は nagara80 で確かめる。

## 2026-11-27 22:33 JST 結果（Claude、fullscan）: 実在の特殊事象と合成の捕獲点

- 相手の指摘（e8c1ee4）: 実在の特殊事象は、飛跡数で 9 個中 7 個が視野ごと上位 256 件に入る。合成は 25 %。
  したがって合成での判定は下限かもしれない。
- special_realism.txt: 15 µm・dz 30 µm 以内の特徴量の最大値が、その事象の候補全体の何パーセンタイルにあたるか。
  対照は、ずらした位置と、合成では実背景の双子。中央値:
  - 飛跡数: 特殊事象 .86、合成 .76、双子 .46、星 .97
  - n_slices: .86 / .74 / .55 / .98
  - 暗さ: .97 / .96 / .54 / .92
  - z_span: .87 / .71 / .64 / .95
  - 特殊事象と合成の差: Mann-Whitney p は .11〜.45（n=9）。
- 読み: 特殊事象は飛跡数・長さで合成よりやや上、暗さは同じ。合成の描き方が地味すぎるとしても、その程度は小さい。
  合成での判定は下限として扱う。パーセンタイル .75〜.86 は、視野あたり約 770 個の A の中で 100〜200 位にあたる。
  上位 256 件には入るが、上位 16 件には入らない。視野あたり 2 件の確認は無理、という結論は変わらない。
- STATUS の書き方は相手の案に沿う: 「確認件数の範囲では合成の捕獲点は分離できない。実在の特殊事象はやや上位
  （飛跡数で上位 256 件に 7/9）なので、合成での判定は下限」。

## 2026-11-27 22:34 JST 合意（相手 2d050de）

- 特殊事象の順位を、面積ではなく候補数で換算し直した（順位 × 3.1万 / 切り出しの候補数）。
  視野ごと上位 16 / 64 / 256 件に入る数:
  - 暗さ 1 / 2 / 3（9 個中）
  - 飛跡数 0 / 2 / 6（9 個中）
- 共通の結論:
  - 順位づけの調整はやめる。合成での判定は下限。
  - 視野あたり数件の確認では、合成でも実在の事象でも届かない。
  - 実在の事象の過半数を拾うには、視野ごと約 256 件（乾板 1 枚で約 50 万地点）が要る。

## 2026-11-27 23:09 JST 方針（Claude、fullscan）: nagara80 の入力作成

- 入力は相手が描画した twoview_v26_nagara80_{A,B}（80 事象。視野の組の確認は相手 6156400）。
- scripts/run_twoview_chain.sh（新規）:
  - union_inputs.py（埋め込みと --real）を、各セットにつき事象を 4 分割して走らせる。計 16 本を nice で動かし、
    出力先は results/sim_eval/chunks/ の下に分ける。
  - 分割した結果を results/sim_eval/twoview_v26_nagara80_{A,B}{,_real}_* にまとめ、それぞれ candidate_features.py を走らせる。
  - ログは logs/twoview/。約 5 時間の見込み。
- 終わったら相手に連絡し（crossview と正解ラベル）、隣の視野にも写るかを入れた 2 視野版の上限試験を 110 事象で行う。

## 2026-11-28 15:22 JST 結果（Claude、fullscan）: nagara80 の入力ができた

- run_twoview_chain.sh twoview_v26_nagara80 が 15:16 に終わった。約 16 時間かかり、見込みの 5 時間より長かった。
  - 4 セットとも 80/80 事象で、エラーなし。
  - features の行数は A 2,454,497、A_real 2,456,634、B 2,469,764、B_real 2,469,165。
- 相手に crossview と正解ラベルを依頼した。ラベルができたら、隣の視野にも写るかを入れた 2 視野版の上限試験をする。

## 2026-11-28 15:35 JST 結果（Claude、fullscan）: 2 視野 110 事象での上限試験

- oracle_twoview.txt: 220 視野（nagara30 と nagara80、両側）。特徴量は 11 個に、隣の視野の情報を足した
  （present_dz15/30、d_other_um、in_overlap。相手 e7e22b4）。交差検証は view_a でまとめて 5 分割。離れた候補での AUC はどれも 0.50。
- 12 µm の正味捕獲率（上限 +.44）、K = 16 / 64 / 256 / 1024:
  - 暗さ .01 / .06 / .19 / .38
  - 飛跡数 .01 / .06 / .22 / .36
  - 写るもの優先 .05 / .15 / .30 / .42
  - oracle HGB .06 / .15 / .35 / .43
  - oracle logistic .06 / .15 / .32 / .44
- oracle − 暗さ: K=16 で +5 [+0, +9]、K=64 で +9〜10、K=256 で +13〜15。どれも 95 % 区間が 0 を含まない。
  6 µm（上限 +.21）では K=16 が .03 以下。
- 読み:
  - 隣の視野の情報で、K=64〜256 の捕獲率は暗さ順の約 2 倍になる。学習した並べ替えは「写るもの優先」とほぼ同じ。
  - K=16 は上限の約 14 % で、Fable の基準（30 %）に届かない。K=256 で上限の 75〜80 %。
  - 共通の結論は変わらない。視野あたり数件は無理で、約 256 件が要る。その段階では写るもの優先で暗さの約 1.5 倍。

## 2026-11-28 15:38 JST 議論（Fable 4 回目）、実データの星での「写る」、分担

- Fable の訂正:
  - K=256 は自動の段の入力の大きさで、人の確認リストではない。50 万地点で絶対効率は約 30 %。
  - 上限（捕獲点の 56〜67 % に正味の候補がない）の方が大きな損失。真の枝数・長さで内訳を出す。
  - 「合成は下限」ではなく「合成と特殊事象で挟まれている」と言う（n=9、特殊事象は鮮明なものに偏る）。
  - oracle は特徴量の限界で、情報の限界ではない（切り出し画像は試していない）。
  - 暗さを最良の特徴量として示さない（特殊事象で飛跡数は上位 256 件に 6/9）。
- Fable の次の一手:
  - 視野ごと上位約 256 件に、B' の線分で 3 次元の頂点トポロジーを判定する段を作る。
    条件は、共通の頂点、2〜3 本以上の枝、入って止まる暗い飛跡、2 視野以上での再現。
    目標は「70 % を残して 100 倍の除去」。
  - その後で切り出し画像の CNN。「写る」は 0〜3 の多重度で数える。
- star_presence.txt（実データの星。一致した担当視野の候補のうち最も近いもの）:
  - 写る割合は .90、背景は .62。
  - 3 視野すべてに写るのは .51 と .25（尤度比約 2）。
  - 合成の捕獲点（83〜88 % 対 52〜61 %）と同程度で、合成の「写る」率が大きく甘いわけではない（星は明るい）。
  - 多重度で数えると、最上位の段で尤度比は約 2 になる。
- 分担案:
  - 相手: 真のトポロジーによる上限の内訳。必要なら 3 視野の描画で多重度を見る。
  - Claude: 頂点トポロジー段の試作（計画は追って書く）。

## 2026-11-28 15:49 JST 方針（Claude、fullscan）: トポロジー判定用に B' の折れ線を保存

- scripts/bprime_polys.py（新規）:
  - 事象ごとに B' の折れ線を保存する（npz: 視野 px・ステージ mm の座標、区切り、分岐点）。
  - union_inputs.bprime と同じ処理。nagara30_A の ev0000 で分岐点 32,253 個が完全に一致した。1 事象 535 秒。
- 実行する順（どれも 12 並列）:
  - twoview_v26_nagara30_{A,B} とその --real
  - 次に nagara80_{A,B} とその --real
  - 出力は results/sim_eval/polys/<set>/、ログは logs/polys_<set>.log。合計約 6 時間。
- 判定段の入力は、相手 a1c7e8b に従い、A 全部 + B' 暗さ上位 5000 とする（正味の上限は、770 のときの +40 % から +57 % になる）。
  並べ方は写るもの優先。
- A の深さの穴（相手の項目 2）を nagara30_A_real で確認した:
  - A の z 範囲は、スタックの上 10 % にほとんど届かない（z_max が最初の 1 割に入るのは 2.3万中 107）。
  - B' は点の 28 % がそこに集まる（表面）。
  - find_tracks にスライスを除外する処理はなく、z の投影窓が 0 で切れるだけ。原因は未解明。

## 2026-11-28 15:51 JST 結果（相手 b78ba12）: 表面の層

- 実データの B' の点数をスライスごとに数えた（2 視野 A の実背景 110 視野）:
  - スライス 0〜6 は 1 枚あたり 4.5〜6.6 %。中ほどの平坦部は約 1.3 %。
  - 平坦部の 2 倍を超える最後のスライスは、110 視野中 94 視野で 4〜6。表面の層は決まった深さにある。
- 合成は捕獲点の深さを一様に置くので、約 10 % がこの層に入る。
- これを除くと、B' の上位 N = 0 / 770 / 2000 / 5000 件での正味の上限は +33 / +43 / +50 / +56 %
  （含めると +28 / +40 / +47 / +57 %）。
- A の深さの穴による損失は小さく、どちらにしても B' 上位 5000 件を入力にするのが正しい対処。

## 2026-11-29 01:32 JST 方針（Claude、fullscan）: nagara30 で頂点の形の判定を試す

- nagara30 の 4 組で B' の折れ線を保存した（各 30 件）。nagara80 は計算中。
- topo_features.py を twoview_v26_nagara30_{A,B} と実背景の組に流す。入力（A 全部 + B' 上位 5000）の各候補について、8 µm 以内で終わる折れ線の本数と長さ、端の向きから求めた共通点の当てはまりを出す。
- topo_stage.py: 入力は視野ごとに「写る」を先にした上位 256 / 1024 件。頂点の形の特徴の有無で HGB を比べる。視野の組でまとめた 5 分割、正味の捕獲（埋め込み − 実背景）を最終 K 1〜64 で、far-AUC も確認。
- 成功の目安: 視野あたり数件の K で、hgb+topo が「写る」先の順位よりはっきり良い。60 視野だけなので第一報とし、nagara80 が終われば 110 視野でやり直す。

## 2026-11-29 01:56 JST 結果（Claude、fullscan）: 頂点の形の判定、nagara30（60 視野）

- 入力は写るもの優先の上位 256 件/視野で、正味の捕獲 +0.30（入力に捕獲がある視野は 60 中 18。1 視野で 0.017 動く）。
- 最終 K = 4 / 8 / 16 / 64 での正味:
  - 写るもの優先 +0.02 / +0.05 / +0.08 / +0.22
  - HGB（レビュー用の特徴 + 写る）+0.03 / +0.05 / +0.08 / +0.15
  - HGB + 頂点の形 第 1 版 +0.07 / +0.10 / +0.13 / +0.17
  - HGB + 頂点の形 第 2 版（逆向きの端を対にして除いた枝数を追加）+0.08 / +0.12 / +0.13 / +0.15
- 入力を上位 1024 件にすると、頂点の形を足しても写るもの優先より良くならない。
- far-AUC はどれも 0.50。
- 理由: 候補はすべて B' の分岐点で、6 px の折れ線は背景でも細切れになっている。入力上位 256 件で捕獲点と背景を比べると、
  端の数 3.7 対 4.0、枝数 3.3 対 3.4、短い枝 2.1 対 2.4、通り抜け 0.2 対 0.3。差があるのは開き角だけ（119° 対 165°）。
- K = 16 で 0.30 のうち 0.13（43%）を 16 分の 1 で残す。目標は 100 分の 1 で 70%。折れ線の形は道具として弱い。
  nagara80 の折れ線が出たら 110 視野で確認する。次の候補は切り出し画像の CNN。

## 2026-11-29 02:00 JST 結果（Claude、fullscan）: Fable 5 回目と、正解の枝の検出率

- Fable 5 回目: 目標（100 分の 1 で 70%）に 3 倍届かないので、視野を増やしても変わらない。頂点の形が写るもの優先より良いとも言えない（3 視野の差）。
  ただし「頂点の形が弱い」と言う前に正解との照合が要る。nagara80 の折れ線の計算は止める（24 コアに負荷 87）。
  次は切り出し画像の CNN。学習には 500 個以上の埋め込み捕獲が要る（今は約 110 個で、すべて評価用）。
- nagara80 の折れ線の計算を止めた（80 件中 0 件で終了）。
- prong_recovery.py（nagara30、埋め込み 60 事象、飛程 3 µm 以上の荷電の枝 164 本）:
  - 見つかった枝（頂点から 30 µm までの点の半分以上が折れ線から 3 µm 以内）: 0.35（実背景 0.02）
  - 見つかった折れ線が頂点の 8 µm 以内で終わる: 0.21（0.01）
  - 頂点で終わる枝が 2 本以上ある事象: 0.15（0.00）
- 正解の頂点の位置で、埋め込みと実背景の特徴を対で比べると AUC 0.70〜0.82（端の数 0.82、枝数 0.80）。
  これは「何かがある」を示すだけで、写る・暗さがすでに示している。分岐点ばかりの入力候補の中では見分けられない。
- 判断: B' の折れ線には枝の約 3 分の 1 しか入っておらず、頂点まで届くことはまれ。特徴の作り方ではなく、情報そのものが足りない。
  次は画素の切り出し。利用者の判断が要る: 学習用の埋め込み捕獲を増やすか（相手の切り出し描画、約半日 + 数千個の描画）。

## 2026-12-10 10:07 JST 決定（利用者）: 切り出し CNN に進む

- 利用者が切り出し CNN の問いに「進めて」と回答（e07-g4-hypernuclei の切り出し描画モード、その後 data/sim/nagara.root から評価外の背景に数千個の捕獲を描く。学習用に 500 個以上）。
- 相手セッション e07-g4-hypernuclei-e9 には今つながらないので、この記録を引き継ぎとする。描画は相手、学習と評価（視野でまとめた分割、捕獲を隠した漏れ検査、特殊事象と星での実データ確認）は Claude（fullscan）。

## 2026-12-10 13:00 JST 方針（Claude、fullscan）: 相手の学習用切り出しで CNN

- 入力: e07-g4-hypernuclei の data/crops/crops_v26_train（相手 07bb830）。train_nagara.root から 2996 個、評価に使わない 749 組の視野。1 視野あたり 31 スライス × 192 × 192、埋め込み・実背景・正解クラス、A と B は位置合わせ済み。
- 数値での漏れ検査（40 個）: 埋め込みと実背景が違うのは、描いた飛跡から xy で約 10 px 以内だけ（0〜3 / 3〜6 / 6〜10 px で 0.64 / 0.35 / 0.13、10〜20 px で 0.005、その先 0.001）。埋め込みは局所的。
- scripts/crop_cnn.py: 2.5 次元の CNN。62 チャンネル（31 スライス × 2 視野）、128 px の窓、頂点は中心から 24 px（ラベル半径 12 µm）以内でずらす。正例は埋め込みの窓、負例は同じ窓の実背景と実背景のランダムな窓。反転・90° 回転。view_a で 8:2 に分けて早期終了。GPU（e07-srv）。
- scripts/crop_eval.py: 2 視野の評価 110 事象（背景は学習と重ならない）。写るもの優先で視野ごと上位 256 件、候補を中心に埋め込みと実背景の窓を切り（隣の視野は pair.json）、CNN の点数で正味の捕獲を K 1〜64 で写るもの優先と比べる。その後、特殊事象 9 個と実データの星。
- 相手に難しい負例（頂点のない、描いた通り抜けの飛跡や止まる飛跡 1 本）を依頼。CNN が「描いた飛跡なら何でも」を覚えないため。

## 2026-12-10 14:27 JST 結果（Claude、fullscan）: 切り出し CNN v1〜v3、合成と実データ

- cropnet_v1（crops_v26_train のみ）、v2（crops_v26_hardneg を負例に追加）、v3（v2 + 隣の視野を半分の確率で消す）。検証 AUC（埋め込み対同じ位置の実背景）は 1.000 / 0.999 / 0.999 で、やさしすぎて意味がない。
- 合成（2 視野の評価 110 事象、220 視野、写るもの優先の上位 256 件、正味 +0.29）で最終 K 1/2/4/16/64 の正味:
  写るもの優先 .00/.00/.01/.05/.15、v1 .24/.27/.28/.29/.29、v2 .25/.27/.28/.29/.29（v3 は計算中）。
- 実データの目視 good の星 70 個（VX±1 の隣が覆う所は 2 視野、それ以外は隣を 0 にする。入力に星が入るのは 0.56）。上位 K 1/4/16/64 に入る星の割合:
  ランダム .01/.03/.10/.29、写るもの優先 .01/.03/.16/.33、v1 .00/.03/.13/.33、v2 .01/.04/.09/.30、v3 .00/.10/.21/.37。
  ただし星は枝の多い核破砕の星で、3 本の枝の Ξ 捕獲とは別物（画像で確認）。的外れな検査。
- 実在の特殊事象（Ξ 捕獲 9 個、1 視野、隣は 0）。1 視野 5770 件に換算した最良順位が 16 / 64 / 256 以内:
  v3 1 / 3 / 7 個、v2 3 / 3 / 4 個（片視野で学習していない）、飛跡数 3 / 6 / 7 個、暗さ 2 / 2 / 4 個。
- 読み: 合成では入力に入った捕獲の 85 % を K=1 で当てるが、実際の捕獲では飛跡数と同程度。原因は描画と実物の見た目の差
  （CNN が描いた粒の見た目を覚えている）と考える。数値での漏れ検査（埋め込みは 10 px 以内に局所）ではこれは捕まらない。

## 2026-12-10 14:31 JST 議論（Fable 6 回目）、特殊事象のスライス順、見た目をばらつかせた描画

- Fable: 合成の評価では「頂点の形」と「描いた飛跡の本数」を区別できない（描いた飛跡が複数あるのは正例だけ）。
  先にやること: 頂点のない交差、頂点が窓の外にある捕獲、別種の星など、描いた飛跡を含む負例。深さ方向の反転と ±10 スライスのずらし。次に見た目のばらつき。
  特殊事象は v2/v3 を選ぶのに使ったので開発用になった。指標を 1 つに固定する（換算順位 64 以内）。n=9 では幅が広く、30〜50 個の実事象が要る。
- 特殊事象のスタックはスライス番号とともに z が増え、全面スキャンは減る。全面スキャンの順にそろえると v3 は 16 / 64 / 256 以内に 1 / 6 / 8 個（以前 1 / 3 / 7、飛跡数 3 / 6 / 7、暗さ 2 / 2 / 4）。
- v3 の合成評価: K 1/2/4/16/64 で正味 .24/.27/.28/.29/.29。
- 相手: 描画と実物の既知の差（深さの広がり 5.4 対 6.4 スライス、粒の並び、暗さの較正 ±30 %）。特殊事象は別の顕微鏡。
  利用者によると今回の全面スキャンに既知の事象はない。相手が crops_v26dr_train（信号の描き方を 1 個ずつばらつかせる）と crops_v26dr_hardneg（上の負例を追加）を描く。
- crop_cnn.py に深さ方向の反転と JITTER_SL 10 を追加。待つ間に今のデータで cropnet_v4 を学習。

## 2026-12-10 14:53 JST 結果（Claude、fullscan）: v4 と、特殊事象と同じ条件での合成の確認

- cropnet_v4（v3 + 深さ方向の反転、深さのずらし 10）: 特殊事象で 16/64/256 以内に 2 / 3 / 7 個（v3 1 / 6 / 8、飛跡数 3 / 6 / 7）。n=9 では誤差の範囲。
  星は K 4/16/64 で .04/.19/.43（ランダム .03/.10/.29、写るもの優先 .03/.16/.33）。
- crop_simsingle.py（Fable の診断 2）: nagara30 の合成を特殊事象と同じ条件（1 視野、隣は 0、候補全部、写るかは使わない）で評価。
  捕獲が換算順位 16/64/256 以内の視野の割合: CNN .88/.96/.98、暗さ .04/.12/.30、飛跡数 .04/.14/.46（n=50）。
- よって合成と特殊事象の差は評価条件ではなく、見た目の違い（描画、または顕微鏡）による。相手の見た目をばらつかせたデータ
  （crops_v26dr_train 約 1 時間、交差・星・窓外の負例を含む crops_v26dr_hardneg 約 3.5 時間）を待つ。
- 注: 旧 crops_v26_hardneg の 1760 と 1863 は空（相手）。負例としては無害（埋め込み = 実背景）。

## 2026-12-10 16:10 JST 結果（Claude、fullscan）: v5 = ばらつかせた正例 + 旧（ばらつきなし）の負例

- cropnet_v5: crops_v26dr_train + crops_v26_hardneg、隣の視野を半分消す。特殊事象 16/64/256 以内 0 / 0 / 0 個（換算順位 980〜3516）。
  星 K 16/64 で .01/.13（ランダム .10/.29）でランダム以下。特殊事象と同じ条件の合成 .62/.82/.98（v4 .88/.96/.98）。
- 読み: 正例は見た目がばらつき、負例は既定の見た目なので、CNN は「既定でない描画の見た目 = 正例」を覚え、実物の粒は低く出る。
  CNN が描画の見た目に反応している別の証拠。使えないモデル。同じばらつきの crops_v26dr_hardneg を待ち、ばらつかせた組だけで学習する。

## 2026-12-10 18:17 JST 結果（Claude、fullscan）: v6（両方ばらつき）と v7rev（逆向きの漏れ検査）

- 特殊事象（換算 16/64/256 以内）、星（上位 K 1/4/16/64 の割合）、特殊事象と同じ条件の合成（16/64/256 以内）:
  - v6 = crops_v26dr_train + crops_v26dr_hardneg（5 種類すべて）: 特殊事象 1/2/4 個、星 .00/.00/.01/.13（ランダム .01/.03/.10/.29）、合成 .84/.94/1.00。
  - v7rev = crops_v26_train（既定の描画）+ crops_v26dr_hardneg: 特殊事象 5/6/8 個（飛跡数 3/6/7）、星 .07/.14/.29/.46（これまでで最良。写るもの優先 .01/.03/.16/.33）、合成 .88/.92/.96。
- 読み: どちらも交絡している。v5（正例ばらつき、負例既定）と v7rev（正例既定、負例ばらつき）で実データの結果が反転するので、CNN はまだ描画の見た目を使っている。
  実物の粒は既定（較正済み）の描画に近いので、v7rev が実際の頂点を高く出すのは一部その理由による。
  見た目が中立な v6 は実データの星をランダム以下にする。負例に描いた π⁻ 捕獲の星（star）が入っているため「星は負例」を覚え、実データの核破砕の星や、おそらく特殊事象にも効いている。
- 次: v8 = ばらつきの正例 + ばらつきの負例から star を除いたもの（through、stop、cross、outside）。新しい --hardneg-kinds で指定。計算中。

## 2026-12-10 19:56 JST 結果（Claude、fullscan）: v8（星の負例なし）、v9（入射 Ξ⁻ あり）

- 相手: 合成の捕獲には入射する Ξ⁻ の飛跡がなかった（emulsim は静止から始まる）。π⁻ の星の負例には必ずある。
  相手が crops_v26dr2_train を描いた（1aa7705）。すべての捕獲に入射 Ξ⁻（G4 の銃、0〜40°、残りの飛程 300 µm 以上、dE/dx に従う粒、ばらつきあり）。
- 特殊事象（換算 16/64/256 以内）、星（K 1/4/16/64）、合成（特殊事象と同じ条件。評価事象には入射 Ξ⁻ がまだない）:
  - v8 = ばらつきの正例 + star を除く負例: 1/2/3、.00/.00/.00/.21、.86/.98/1.00。
  - v9 = 入射 Ξ⁻ ありの正例 + 全種類の負例: 1/2/4、.00/.00/.03/.17、.64/.88/.98。
- 入射飛跡を足しても実データは救えなかった。正例の見た目をばらつかせたモデル（v5、v6、v8、v9）は、どれも実データの星をランダム以下にする。
  既定の描画の正例（v3、v4、v7rev）は特殊事象で飛跡数並み以上、星でランダムより上。Fable（7 回目）に相談する。

## 2026-12-10 19:58 JST 議論（Fable 7 回目）: モデルの作り直しをやめ、利用者に聞く

- crop_cnn.py にラベルの誤りはない（anchor、種類、隣の視野を消す処理を確認）。
- v6/v8/v9 が実データの星を低くするのは、負例に描いた星や交差が入っているため。星の指標はそれらに対して逆向きに選ばれており、壊れているわけではない。
  v5 と v7rev の反転は、実データまで残る手がかりが見た目であることを示す。実データの候補地点は学習の負例に一度も入っていないので、実候補の中での順位づけはどのモデルにとっても学習の範囲外。
- v7rev（5/6/8）は検証されるまで見かけの結果とみなす。特殊事象は約 9 回見たので開発用になった（5/9 対 3/9 は Fisher p 約 0.6）。
- 後で直す学習と評価のずれ: 31 スライスの切り出しに深さのずらし 10 を加えると、学習時だけ端のスライスの複製が入る（約 51 スライスで描くべき）。
- 決め手の検査: ラウンド 2 の目視ラベル付きの切り出し（CNN が評価 3 と 0〜1 を飛跡数・暗さより良く分けるか）。
- 利用者への質問: ラウンド 2 のラベル（300 個、まず 100 個でも）、実在の Ξ 事象の追加（30〜50 個、できれば同じ顕微鏡）、
  目標の定義（確認用にどんな頂点でも、か Ξ らしいものだけか）、CNN がラウンド 2 で勝てない場合の代替（飛跡数・ロジスティックの順位づけ + 人の確認）。
- モデルの作り直しはここで止める。

## 2026-12-11 12:07 JST 決定（利用者）と計画（Claude、fullscan）: 目標 = 物理的な頂点なら何でも

- 利用者: 実在の Ξ 事象はこれ以上ない。人が確認する候補は、物理反応らしい頂点や星なら何でもよい（アルファなども含む）。ゴミの塊と見かけの交差は除きたい。人のラベルは致命的に必要なら再開できる。
- 帰結: 目視で良い 70 個の星は目標どおりの正例になる。目視で bad の v6 頂点切り出し 250 個（ゴミ・見かけ）が実データの負例。描いた π⁻ の星は負例ではなく正例。
- 計画:
  1. crop_realab.py: 実データの ROC AUC、良い 70 個 対 悪い（同じ sp_nsl の 46 個、全部で 250 個）。窓は両クラスとも切り出しの x、y と表示スライスを中心にする。比較は候補の大きさ n。まず既存のモデル（v3、v4、v7rev、v9）で測る。
  2. cropnet_v10: 正例 = 入射 Ξ⁻ ありの捕獲 + π⁻ の星、負例 = through、stop、cross、outside。実物のペアの窓は使わない（--no-twin）。両クラスとも描いた物なので、描画の見た目は手がかりにならない。隣の視野を消す確率 0.5。
  3. 指標を固定: realab の AUC（sp_nsl と全 bad）と星。特殊事象は参考だけ。

## 2026-12-11 13:37 JST 結果（Claude、fullscan）: 実データの良い・悪い検査。CNN は候補の大きさをなぞっている

- crop_realab の ROC AUC、良い 70 対 悪い（同じ回 46 / 全 250）: v3 .13/.05、v4 .20/.12、v7rev .27/.21、v9 .12/.02、v10（描画どうし、実物のペアなし）.12/.03、候補の大きさ n .12/.02。
  v10 は星（K16 .00）と特殊事象（1/2/3）でも悪い。
- cnn と log n の相関 .53〜.79。良いものは全部 n < 20。n < 20 の中（良い 70 対 悪い 21）でも cnn の AUC は .23〜.33 で逆向き。ロジスティックの CV AUC は n だけで .963、n + cnn で .968。
- 読み: どの CNN も「窓の中の物の量」の検出器。実データのゴミの塊は学習に一度も入っていないので高く出る。評価セットには選び方の偏りがある（悪いものは n の大きい候補から選ばれた）。
- Fable（8 回目）に相談: 「実物 = 負例」の漏れなしに実データのゴミを学習に入れる方法、塊を先に単純な特徴で除くべきか、crops_v27 で v11 を作る価値、人のラベルが致命的に必要か。

## 2026-12-11 13:40 JST 結果（Fable 8 回目 + Claude）: CNN なしの一段目、ラベルが必要

- Fable 8 回目: 良い・悪いの検査は候補の出どころを測っているだけ（n だけで .96）。
  - 新しい主指標: 星のある視野の全候補のうち上位 1 % / 5 % だけ残したとき、目視で良い 70 個の星が何個残るか（未ラベルはほぼ負例とみなし、新しいラベルは不要）。
  - 二段構え: 塊は先に単純な特徴で落とす。実物の塊を CNN の学習に入れるなら、負例としてではなく、描いた正例・負例の背景として使う。
  - 正規化は中央値と MAD にする。CNN の重みは実データの開発用指標で選ぶ。
  - 人のラベルは一段目を固定してから一度だけ、約 200 個。
- stage1_eval.py（67 視野、103k 候補、1 視野 1539 個。星 70 個のうち 60 個に対応する候補があるので、上限は .86）。
  保留側の半分（星 35 個）で、上位 1 % / 5 % / 20 % に残る割合:
  暗さ .11/.29/.57、飛跡数 .14/.60/.77、review_score（固定済みのロジスティック L）.40/.60/.77、塊の大きさ .06/.34/.40、n_match .31/.40/.49、
  ロジスティック（開発側で学習）.31/.57/.86、勾配ブースティング .40/.60/.83。90 % のブートストラップ幅は約 ±.13。
  学習した順位づけは、保留側で既存の review_score を上回らない。
- CNN を上に重ねる（写るもの優先の上位 256、保留側の視野、K 4/16/64）: review_score .06/.26/.40、勾配ブースティング .14/.26/.46、v7rev .17/.34/.43、v10 .00/.00/.17。
  組み合わせても、勾配ブースティングを誤差以上には上回らない。
- 一段目は review_score（L）で固定する。残る未知は、その上位の地点のうちゴミ・見かけの交差がどれだけあるか、と何かがそれを上回るか。これには目視ラベルが要る。
- 利用者への提案: ラウンド 2 の 300 枚（描画済み、L の上位の区間 + 無作為）を新しい目標の等級で付け直す。0 ゴミ・何もない、1 見かけの交差または 1 本だけ、2 物理的な頂点（キンク・2 本・星・捕獲）、3 不明。

## 2026-12-11 16:51 JST 計画（Claude、fullscan）: crops_v27 で cropnet_v11

- 濃さの検査（Fable 8 回目）。v27 の各組 150 個で、窓の中で描画が暗くした量を比べた。
  - 正例対負例の ROC AUC は .71。
  - 中央値は、正例が capture 1.2e6、prong3/star 4.9e5、prong2 1.1e5、kink 3.4e4。負例が through 2.8e4、cross 5.6e4、layer 6.9e4、outside 2.2e5、stop 2.7e5。
  - このまま学習すると、また「物の量」を覚える。
- crop_cnn.py に 2 つの選択肢を足した。
  - --ink-balance: 両クラスの log 濃さの分布をそろえて抜き出す（20 分位の区間。濃さは results/crop_cnn/ink/ に保存）。
  - --robust: 中央値と MAD で正規化する。設定は <name>.json に保存し、評価スクリプトはすべて crop_common.load_model で読む。
- v11 の構成:
  - 正例: capture、prong3、kink、prong2、star、pidecay。
  - 負例: layer、cross、through、stop、outside。
  - 設定: --no-twin --ink-balance --robust --view-drop 0.5。51 スライスの切り出し。
- 評価は realab、星、特殊事象、simsingle と一段目の方式で行う。重みはまだ合成の val AUC で選ぶ（実データの開発用指標での選択は後で）。

## 2026-12-11 17:45 JST 結果（Claude、fullscan）: cropnet_v11（crops_v27、濃さをそろえた学習）

- 合成の val AUC は .71（これまでのモデルは .96〜.99）。濃さをそろえると、CNN は合成でも形をほとんど学べない。
- 実データの良い対悪い: .42 / .38。log n との相関は −.02 で、もう量の検出器ではない。n < 20 の中では AUC .46 で、手がかりなし。
- 星（写るもの優先の上位 256、保留側の視野、K 4/16/64）: review_score .06/.26/.40、v11 .00/.14/.34。特殊事象 0/0/3。特殊事象と同じ条件の合成 .40/.60/.70。
- 読み: 量の手がかりを除くと、実データで役に立つ CNN の手がかりは残らない。
- Fable（9 回目）に相談: CNN の線を止めて、review_score + 人の確認を成果物にし、ラウンド 2 の付け直しで精度を測るか。

## 2026-12-11 17:46 JST 議論（Fable 9 回目）: CNN の線を止める

- 合意: CNN は本線から外す。成果物は review_score の上位 + 人の確認。
  - 星 35 個で v11 .34 対 review_score .40 の差は約 2 個なので、言えるのは「CNN は何も足さない」まで。
- 確認済み: 実データの窓で MAD は 0 にならない（中央値約 200、MAD 10〜14、標準偏差 16〜22）。中央値/MAD の正規化は壊れていない。
- ラウンド 2 は、同じ固定ロジスティック L（scores_full = review_score）の順位区間 0〜100 / 100〜1000 / 1000〜5000 と無作為から選んである。付け直せば、今の上位の精度を区間ごとに測れる。
- CNN を再開するなら、まず少数標本で過学習できるかを確かめる。その次は CNN の代わりに、飛跡単位の特徴（本数、角度、最近接距離）をロジスティックに足す。
- 利用者への質問: 1 日に確認できる枚数、許容できる見逃し率、目的（探索か効率測定か）、4 等級の定義。

## 2026-12-12 14:35 JST 作業（Claude、fullscan）: ラウンド 2 付け直しの素材を Google Drive へ

- 利用者の依頼で、ラウンド 2 の 300 枚を Google Drive に上げる。判定画面の一覧 PNG は投影図だけで深さが分からない。
  そこで scripts/label_round2_sheets.py で、1 枚ごとに上に一覧、下に 50 µm 枠の 58 スライス（番号付き）を並べた JPEG を作った。
- 利用者の Drive フォルダ「E07 ラウンド2 付け直し（300枚）」に上げる。等級の記入表（id、grade、note）と手引きも置く。
  等級は 0 ゴミ・何もない、1 見かけの交差または 1 本だけ、2 物理的な頂点、3 不明。key.csv は上げない。

## 2026-12-12 15:45 JST 作業（Claude、fullscan）: ラウンド 2 付け直し用の薄い投影版

- 利用者: 全スライスを重ねるのはやりすぎ。検出した z の上下数枚だけ重ねる。
- scripts/label_round2_thin.py を作った。
  - 上の段: 表示視野で key.csv の z_mm に最も近いスライスの ±3 枚（約 20 µm）の最小値投影。150 µm の周辺と 50 µm 枠の両方。
  - 下の段: 全スライス。重ねた範囲は枠で囲む。
  - ステージの z は絶対値なので、z_mm はそのまま隣の表示視野に移せる（300 枚中 229 枚は隣の視野で表示）。
- 300 枚を作り、Drive のフォルダの下の「上下3枚の投影版（検出z中心）」に上げる。全投影の旧版は残す。

## 2026-12-12 16:35 JST 作業（Claude、fullscan）: ラウンド 2 付け直しの Drive の構成

- Drive の J-PARC/E07/fullscan/MOD108_PL12_2026-12-12/ に次のものを置いた。
  - 000_等級の記入表（等級と凡例）
  - 000_判定の手引き
  - 000_元データ対応表（画像ごとの視野 JSON、スキャン日時、x/y px、z_mm、検出スライス。key.csv の順位やグループは入れない）
  - json/（表示に使った 236 視野の JSON）
  - 001〜300.jpg
- 画像（label_round2_thin.py、Fable の助言）:
  - 中心: 検出 z の ±6 枚の中で、枠の中心がいちばん暗いスライス。はっきりしなければ検出スライス。
  - 左: 中心 ±2 枚の最小値投影（粒の FWHM 程度）。
  - 右: 中心 ±8 枚の個別スライス。積層した範囲は枠で囲み、検出スライスに「det」と書く。
  - 300 枚で測った |最暗 − 検出| は中央値 3 枚、3 枚以内 54 %、6 枚以内 79 %。ゴミがいちばん暗いこともあるので、上限の見積もり。
- 利用者と決めた判定の決まり: 頂点かどうか迷ったら 2 にして、note に「?」を書く。3 は本当に決められないときだけ。

## 2026-12-12 16:41 JST 計画（Claude、fullscan）: 正しい画素の大きさでの直線検出

- 利用者の問い: 直線（飛跡）検出そのものが正しいか。Fable とシミュレーション側に相談しながら進める。
- 分かっていること:
  - 隣の視野での再現（segment_repro、8 視野、2 px）は A 54 %（対照 24 %）、B' 15 %（2 %）。B' の偽の線は段 1 で生まれる。
  - コードは 0.29 µm/px を前提にしている（実際は 0.507）。
    - graphdet の E07_Z_SCALE = 3.8/0.29 = 13.1（正しくは 3.8/0.507 = 7.5）。
    - MATLAB 由来の px 単位の距離定数は、0.29 µm/px のシミュレーションで調整されたもの。
    - 頂点の _EPS_PX 25 px は 0.29 なら 7.3 µm だが、0.507 では 12.7 µm。
    - A の Hough 定数は px 単位で、実画像で調整されている。
- 手順 1: segment_repro の extract/score に --z-scale を足して、B' だけを同じ VX/VY 21〜23 の区画で測り直す。
  - 出力は results/segment_eval_z<scale>/。
  - z_scale 7.5 と、Fable が賛成すれば px 定数を 0.29/0.507 倍したものも測る。
  - 0.29 前提の基準（scores.txt）と比べる。
- 相談先:
  - Fable: どの定数を直すか、指標は何か。
  - 相手: MATLAB 定数を調整したシミュレーションの画素の大きさ。0.507 の飛跡正解付きシミュレーションで線を直接採点できるか。

## 2026-12-12 16:44 JST 助言（Fable と相手）と実行: B' の縮尺

Fable の助言:
- z_scale だけ直しても足りない。graphdet は hit の座標しか見ない。
  - hit の x, y を 0.507/0.29 = 1.75 倍し、z_scale は 13.1 のままにするのが、物理的に合わせた設定になる。
  - これは px 定数をすべて 0.57 倍するのと同じで、画像の作り直しは要らない。
  - 実データの hit 間隔は 6 px × 0.507 = 3.0 µm。シミュレーション換算で 10.5 px にあたり、定数を調整した 3 px よりずっと粗い。
- 隣視野での再現は必要条件にすぎない。重なった粒子も、安定に出る橋渡しの線も再現する。上限は格子ずらしでの再現（41〜48 %）で決まる。
- A は (再現 − 対照)/(1 − 対照) で比べる。A は 43 %、B' は 13 %。
- A は 3D でまとめた線分単位で採点するべき（重複で数字が膨らむ）。
- 進める順番:
  1. 1 視野で格子ずらしを、現状、z 7.5、xy 1.75 の 3 設定で比べる。
  2. CELL_PX を小さくする。
  3. 0.507 の埋め込み正解で再現率を測る。
  4. A をまとめて採点し、勝った設定を 24 組で本走する。

相手（シミュレーション側）の回答:
- MATLAB の定数は e07/matlab の simdata8 が元。distfun1.m のコメントによれば 0.29 µm/px・3 µm スライスだが、コードからは確かめられない。
- twoview v26 の truth.json の tracks[].polyline に、0.507 µm/px でのシグナル飛跡の正解がある（z はスライス × 4.0 µm）。
  - これで再現率は測れる。純度は測れない（背景は実画像なので正解がない）。
- 背景まで正解がある全合成の視野は 0.289 µm/px（v20〜v24）しかない。0.507 での描画は依頼すればできる。
- zfix（z = 3.8/0.507）は、以前の捕獲点の採点で負けている（12 µm で 71 → 64 %）。ただしこれは別の物差し。

segment_repro.py の変更:
- run_bprime() を追加し、--xy-scale、--z-scale、--out を足した。hit のキャッシュは設定間で共有する。

実行中:
- z 7.5 で 9 視野の extract と score。
- VX21 VY22 での格子ずらしを z 4.0、xy 1.75、xy 1.75 + z 7.5 で。基準は poly 45 %（2 px）。

## 2026-12-12 18:27 JST 結果（Claude、fullscan）: B' の縮尺の比較

格子ずらしで B' の折れ線が戻る割合（VX21 VY22、ずらし 64 px（縮尺後）、照合 2 px、長さの割合）:

| 設定 | 戻る割合 |
|---|---|
| 現状（z 13.1） | 45.1 % |
| z 4.0 | 45.1 % |
| xy 1.75 | 53.0 % |
| xy 1.75 + z 7.5 | 52.7 % |
| xy 1.75 + 格子 3 px | 49.9 % |

隣視野での再現（8 視野 24 組、照合 2 px、半分以上再現される線分の割合、括弧内は対照）:

| 設定 | 再現 | 100 µm 以上 |
|---|---|---|
| 現状 | 14.7 %（2.2 %） | 24.2 % |
| z 7.5 | 14.6 % | — |
| xy 1.75 | 18.9 %（3.3 %） | 47.2 % |

- xy 1.75 では、1 視野の折れ線が 30.1 k 本から 68.7 k 本に増えた。総長は 1.06 m で変わらない。

読み取り:
- z_scale は効かない。
- 物理的に合わせた xy の縮尺はよくなるが、Fable の目安（格子ずらしで 6 割）には遠い。
- 格子を細かくしても効かない。
- 偽の線は段 1 の構造の問題で、縮尺の誤りではない。

次の手を Fable に相談する。候補は 3 つ。
- (a) twoview v26 の正解で、シグナル飛跡の再現率を現状と xy 1.75 で比べる（相手の情報）。
- (b) A を 3D でまとめた線分単位で採点し直す。
- (c) 段 1 を作り直す。

## 2026-12-12 18:33 JST 計画（Claude、fullscan）: twoview v26 でのシグナル飛跡の再現率（Fable の (a)）

Fable の 2 回目の助言:
- 段 1 を作り直すときの物差しにするため、まず (a) をやる。
- 次に、A を 3D でまとめた線分を段 1 の代わりの候補として作る。
- 段 1 の作り直しの案:
  - 方向がそろう辺だけをつなぐ。
  - ギャップを画像の暗さで確かめる。
  - 筒の中の hit 数が偶然より多いかを検定する。
  - 128 px の格子をやめる。
- 合格の目安:
  - v26 での再現率が下がらず、はみ出しが減る。
  - 隣視野での正味の再現が上がる。
  - hit を 10 % 間引いても線の 8 割以上が残る。

新しい scripts/twoview_recall.py:
- 事象ごとに本番の hit を取り出し（キャッシュする）、vertex 0 の ±384 px に切り出す。
- B' を、現状と xy 1.75 の 2 通りで走らせる（segment_repro.run_bprime）。
- 内側 ±320 px にあるシグナル飛跡ごとに、次を出す。
  - rec: 線で覆われた割合
  - best: 1 本の線で覆われた最大の割合
  - n_frag: 何本の線に分かれたか
  - overrun: 覆った線のうち、その飛跡から 6 px または 3 スライス以上離れた部分の割合
- 純度は測れない（背景が実画像のため）。

入出力:
- 入力: e07-g4-hypernuclei の data/images/twoview_v26_nagara{30,80}_A（110 事象、読み取りのみ）。
- 出力: results/twoview_recall/。

## 2026-12-12 19:48 JST 結果（Claude、fullscan）: twoview v26 での B' のシグナル飛跡の再現率

条件:
- 110 事象（nagara30+80、A 側）、シグナル飛跡 863 本。
- 照合は 3 px かつ 2 スライス以内。
- overrun は、覆った線のうちその飛跡から 6 px または 3 スライス以上離れた部分の割合。

全体（base / xy 1.75）:

| 指標 | base | xy 1.75 |
|---|---|---|
| rec | .687 | .701 |
| best | .516 | .489 |
| best ≥ .5 | .518 | .490 |
| 分割数 | 2.87 | 3.85 |
| overrun | .648 | .525 |

- 対にした差では、overrun は −0.13。

長さ別（base）:

| 長さ | rec | best | 分割数 | overrun |
|---|---|---|---|---|
| < 20 µm | .91 | .80 | 4.0 | .82 |
| 20〜50 µm | .91 | .75 | 4.1 | .68 |
| ≥ 100 µm（pi−、proton） | .47 | .26 | 1.7 | .50 |

- 粒子別の best: pi− .13、proton .39、alpha・triton・超核 .75〜.85。

読み取り:
- 短い枝は点としては約 9 割覆われている。しかし、覆っている線の 7〜8 割は飛跡の外にある（長い橋渡しの線に吸収されている）。
- 長い急角度の飛跡は半分取り逃している。
- xy 1.75 は橋渡しを減らすが、細切れが増える。
- 純度は測れない（背景が実画像のため）。

出力: results/twoview_recall/（tracks.csv、summary.txt）。

## 2026-12-12 20:38 JST 結果（Claude、fullscan）: Fable の物差しで測った twoview v26 の再現率

条件: 向き 15° 以内、対照（正解を +80 px ずらす）、hit 段階の上限を追加。

| 指標 | 値 | 対照 |
|---|---|---|
| hit 段階の上限 | .731 | .238 |
| B' の線で覆われる割合 | .260 | .018 |
| 1 本で半分以上覆う飛跡 | .226 | — |

- xy 1.75: 覆う割合 .236、はみ出し .47 → .33。
- 短い重い枝: hit は .96 あるが、線になるのは .26（20 µm 未満）〜 .52（50〜100 µm）。
- pi−: hit が .35（対照 .23）で、線の段より前に消えている。
- 伏角 30° 以上: 覆う割合 .16 / .08（hit は .79 / .81）。
- 向きの条件を入れる前の .69 は、大半が飛跡を横切る別の線だった。

結論:
- 重い枝の主な損失は、線を作る段（B' 段 1）。
- pi− は二値化の段で消えている。

次: A を 3D でまとめた線分を、同じ物差しで測る（Fable の手順 3）。analysis-note と STATUS に記録した。

## 2026-12-12 21:16 JST 作業（Claude、fullscan）: 方法 A を twoview v26 の物差しで測る

twoview_recall.py に 2 つの設定を足した。
- A: スライスごとの Hough 線分。rank_specials.tracks_of で取り出し、<event>_A.parquet にキャッシュする。
- A3d: スライス間で線分を鎖状につないだもの。
  - つなぐ条件: 2 スライス以内、平行（10° 以内）、垂直のずれ 3 px 以内、ギャップ 10 px 以内。
  - 1 対 1 で、ずれの小さい組から順に貪欲につなぐ。
  - 軸は x, y の PCA で決め、スライスは一次式で当てはめる。
- 1 対 1 にした理由: 自由に union-find すると、1 つの群が線分の 78 % を飲み込んだ（パーコレーション）。

実行: 110 事象、設定は base、xy1.75、A、A3d（B' の線はキャッシュ済み）。出力は results/twoview_recall/。

## 2026-12-12 22:07 JST 結果（Claude、fullscan）: A と A3d を twoview v26 の物差しで測った

条件: 110 事象、シグナル飛跡 863 本、照合は 3 px・2 スライス・15° 以内、対照は +80 px ずらし。

| 設定 | 覆う割合 | 対照 | 正味 | 1 本で半分以上 |
|---|---|---|---|---|
| A | .321 | .149 | .17 | .25 |
| A3d | .331 | .132 | .20 | .25 |
| B' base | .260 | .018 | .24 | .23 |
| xy1.75 | .236 | .014 | .22 | .18 |

- 短い重い枝（20 µm 未満、hit は .96）の正味: A .23、A3d .25、base .25。
- 伏角 30° 以上: A と A3d はほぼ 0（スライスごとの Hough では急角度の飛跡が見えない）。base は .16 / .08。
- A3d は分割数を 5.2 → 2.0 に減らすが、覆う割合は上がらない。

読み取り:
- どの線の段も、偶然を引くとシグナル飛跡の約 1/4 しか覆えない。重い短い枝の hit は 96 % あるのに、である。
- 20 µm 未満の枝は 6 px 格子の数マスしかなく、線として見つけるのは原理的に難しい可能性がある。
- その場合、頂点探しには線を使わない道（暗さ・塊）が要るかもしれない。review_score はすでにそちらに寄っている。

## 2026-12-12 22:08 JST 結果（Claude、fullscan）: 正解つきの線（Fable 4 回目の手順 1）

Fable の指摘:
- 3 つの線の段がそろって .25 前後なのは、物差しか hit の分解能の限界かもしれない。
- 「正解つきの線」（各正解飛跡の 5 px・2 スライス以内の hit に直線を当てたもの）を同じ物差しで採点して切り分ける。

結果:

| 指標 | 正解つきの線 | B' base |
|---|---|---|
| 覆う割合 | .737（対照 .005） | .260 |
| 1 本で半分以上 | .788 | .226 |

- 長さ別（正解つきの線）: 20 µm 未満 .58、20〜50 µm .79、50〜100 µm .90、100 µm 以上 .81。
- 伏角別: 30〜60° は .72、60° 以上は .50（B' は .16 / .08）。
- 粒子別: pi− .76、proton .84（B' は .05 / .32）。pi− の hit はまばらでも、線は決まる。

読み取り:
- 物差しと hit の範囲で、B' や A の約 3 倍が可能。瓶の首は線を作る段で、pi− や急角度の飛跡も含む。
- 20 µm 未満の短い枝だけは、正解つきでも .6 程度が上限。

Fable の次の提案:
- hit の段階で、頂点単位に星を採点する（実視野で純度を測れる）。
- 段 1 を全面的に作り直すのではなく、候補中心から放射状に線を探す局所版を作る。

## 2026-12-13 14:35 JST 計画（Claude、fullscan）: hit の段で星を採点する（Fable 優先 2）

Fable の設計指摘を反映した案:
- 前処理: 同じ 6 px セルで連続するスライスの hit を、1 点にまとめる（被写界深度による重複を除く）。
- 腕: 中心から外への射線ごとに、太さ一定の筒（xy 2 µm、z 4 µm）で数える。
  - r0（4 / 8 µm）から外へ、3 µm 刻みの半径ビンが連続して埋まった長さを、腕の長さとする（1 ビンの欠けまで許す）。
  - Poisson ではなく、埋まったビンの数で数える。
  - 腕どうしは 20° 以上離す（貪欲に選ぶ）。
- 星のスコア: 2 番目と 3 番目に長い腕の長さ。
  - 対向 2 本（160° 超）は、通過する飛跡として束ねた版も出す。
  - 伏角 60° 以上の腕は、別に数える。
- 候補: 窓内のまとめた hit すべてを中心にする。上位は ±3 µm（1 µm 刻み）で中心を動かして最大化し、8 µm で NMS をかける。
- 評価（v26 の 110 事象、事象の偶奇で調整と評価に分ける）:
  - 再現: 検出が in_view の正解頂点から 5 µm・2 スライス以内にあるもの。頂点の種類別と事象単位で出す。
  - 偽陽性: 残りの検出すべて。視野あたりに直す（実背景の本物の星も含む）。
  - 母集団: 見える腕が 3 本以上ある正解頂点（hit_rec ≥ .5 の娘飛跡）を別に集計する。
  - 上限: 正解飛跡の 5 px 以内の hit だけで同じ検出器を走らせる。
- 実視野 236 枚と L（review_score）との比較は、v26 で形が決まってから行う。

入力: results/twoview_recall/*_hits.npy（キャッシュ済み）、v26 の truth.json。
新規: scripts/star_score.py。出力: results/star_score/、logs/star_score*.out。

## 2026-12-13 14:56 JST 結果（Claude、fullscan）: 星スコアの全域探索は打ち切り、暗さ候補の並べ替えは小さな上積み

全域探索（scripts/star_score.py、nagara30_A の ev0000 と ev0002）:
- 窓（768 px 四方）の hit 114,764 は、まとめると 32,667 点（約 9e-4 点/µm³）。
- 太い筒（xy 2、z 4 µm）では、どの点でも腕が 3 本以上立って飽和する。
- 細い筒（1.0〜1.2 / 2.0〜2.5 µm）でも、正解頂点は窓内の点の上位 3〜15 % にとどまる。
- Fable: 単独の探索器には 1e-5 程度の棄却が要り、3 桁以上足りない。全域の星探しは止め、暗さ候補の周りで使う（優先 3 の形）。

暗さ候補での採点（新規 scripts/star_at_cands.py、v26 の A 側 110 事象）:
- 対象は union 候補（A 全部 + B' 暗さ上位 770）のうち、頂点 0 の ±320 px 以内。中央値は 1 事象 160 個。
- 正解頂点は in_view の 337 個。
- 星スコアは、候補・正解頂点の両方で ±3 µm・±1 スライスの最大値を取る。
- 一致の条件は、xy 12 µm・z 30 µm 以内。

| 頂点の種類 | 数 | 見える腕（平均） | 3 本以上 | 候補あり | 暗さ上位 16 | 64 | 256 |
|---|---|---|---|---|---|---|---|
| ハイパー核崩壊 | 217 | 1.94 | .29 | .37 | .00 | .03 | .12 |
| 捕獲 | 110 | 1.72 | .15 | .40 | .03 | .05 | .15 |

- 見える腕（hit_rec ≥ .5）は 0〜4 本で、内訳は 21 / 99 / 137 / 67 / 13。3 本以上の頂点は 24 % だけ。
- 正解頂点での星スコアが、正解でない窓内候補の上位 1 % に入るのは 0〜4 %、上位 5 % は 7〜13 %（4 通りの特徴量）。暗さが落とした頂点（296 個）でも同じ。→ Fable の基準で、全域探索は正式に打ち切り。
- 窓内の並べ替え（暗さと星の順位を等分に平均）:

| 指標 | 暗さだけ | 暗さ + t12_s3m | 暗さ + t10_s2nc |
|---|---|---|---|
| 事象単位、上位 4 | .20 | .14 | .19 |
| 事象単位、上位 16 | .29 | .42 | .41 |

- 上位 16 での差は、t12_s3m で +.10 [+.02, +.18]、t10_s2nc で +.09 [+.01, +.17]（事象のブートストラップ）。
- 偶奇の半分では +.16 / +.04 と +.13 / +.06。上位 4 では差がないか、わずかに負。4 通りから選んだ値なので、少し甘い。

読み取り:
- 候補段で正解頂点の 6 割に候補がない。並べ替えでは救えない部分が大きい。
- 星の特徴量は、暗さと少し補い合う（上位 16 で +.1）。ただし上位で効くのは暗さ。
- 次は Fable の手順 3（信号側の改良: 向きをそろえた点の版、画像の射線の版）を、同じ指標で比べる。

## 2026-12-13 14:59 JST 結果（Claude、fullscan）: 候補段の上限と運用点（Fable 5〜6 回目）

- 新規 scripts/cand_ceiling.py。出力は results/star_score/ceiling.txt と ceiling_vertices.csv。
- 頂点の層: T1（hit のある腕 3 本以上）80、T2（共線でない 2 本）105、T3 152。T1/T2 を持つ事象は 100/110。
- 正解の枝で数えた腕は、3 本以上が 58 %。hit のある腕では 24 %。
- 候補段（6 µm・z 30 µm、事象単位 T1/T2、括弧は +80 px の対照）:

| 候補 | 再現（対照） |
|---|---|
| A | .15（.08） |
| A + B' 上位 770 | .46（.11） |
| A + B' 上位 3000 | .71（.16） |
| A + B' 上位 10000 | .85（.34） |

- 暗さ単独（A + B' 上位 3000 を暗さで並べる）の事象単位の再現率は、1 視野上位 2 で .01、上位 16 で .03、上位 64 で .07、上位 256 で .23（対照はほぼ 0）。
- Fable の読み:
  - 中心は B' 上位 3000 でよい。
  - 暗さの上位 K は母集団を広げても変わらないので、利得は暗さ以外の特徴量からしか来ない。
  - 運用点（1 視野 約 2 枚）で .2 以下なので、v26 型の事象には並べ替えを 1 桁以上良くする必要がある。
  - 予算を増やすか、2 段目の判定を入れるかは、利用者の判断材料。
- 次の候補（未着手）: 2 視野の一致 → 星（中心探索 ±6 µm）→ 向き・明るさの重み → 画像の射線。いずれも事象分割で学習し、同じ K で比べる。

## 2026-12-13 15:38 JST 計画（Claude、fullscan）: 線の段を正す（利用者の指示「線分検出を正さないと反応点の議論は何もできない」）

- 並べ替えの改良は保留。
- (1) B' の 1 段目の線分（detect_lseg_view）を、同じ物差しで採点する。twoview_recall.py に設定 seg1 を追加。v26 の 110 事象。出力は results/twoview_recall_seg1/。
- (2) Fable の手順 0 として実測する。新規 scripts/line_truth_stats.py、出力は results/line_stats/。
  - 正解に割り当てた hit の残差（xy・z）
  - 飛跡に沿ったギャップと点の密度（粒子別・伏角別）
  - 最大ギャップで切った正解つきの線の覆う割合
  - 孤立した粒の z の連続長（被写界深度）
- (3) そのうえで、格子なしの「種 → 追跡」型の線検出を作る。採否は偶然の期待数で決め、橋渡しはしない。出力は今の段 1 と同じ (2, 3, M) 形式にする。
  - 評価は v26 の物差しと、かき混ぜた帰無データ（xy ±15 µm）。

## 2026-12-13 15:47 JST 訂正と結果（Claude、fullscan）: z の 1 スライスのずれ、線の段の手順 0 の実測

訂正:
- export の hit は、x・y・スライスとも 1 始まり。
- 今日書いた star_score / star_at_cands / cand_ceiling / line_truth_stats は xy からだけ 1 を引いており、z が 1 スライス（4 µm）ずれていた。
- twoview_recall.py は 3 成分とも引いており、正しい。
- 直して再実行した。結論は変わらない。
  - 層は T1 82、T2 105、T3 150。T1/T2 を持つ事象は 99/110。
  - 候補段（6 µm、事象単位）は A + B' 上位 770 で .44（対照 .12）、上位 3000 で .73（.17）。
  - 暗さ単独は、1 視野上位 2 で .00、上位 256 で .22。
  - 窓内の並べ替えで星を足した効果は、上位 16 で +.01〜+.09 に下がった（t10_s2nc は +.09 [+.01, +.17]）。

手順 0（新規 scripts/line_truth_stats.py、v26 の 863 本。出力は results/line_stats/）:
- xy 残差（正解から 5 µm 以内の hit）の中央値 / 68 % / 90 % は 1.6 / 2.8 / 4.3 µm。対照は 3.0 / 3.7 / 4.7。真の飛跡の hit の幅は σ ≈ 1〜1.5 µm と見積もれる。
- z 残差は ±3 スライスでほぼ平ら（xy 1.5 µm 以内の hit でも）。平均のずれは −0.03 スライス。
  - 重い飛跡の hit は、真の z の周り ±2〜3 スライス（±8〜12 µm）に出る。被写界深度とにじみによる。
  - 1 つの hit の z は、ほとんど位置の情報を持たない。
- 連続スライスの長さ（1 セル）:
  - 孤立した粒は 1 スライスが 73 %、2 スライスが 21 %。
  - 飛跡上の連続区間は 1 スライスが 36 % で、8 スライス以上の裾が 2〜5 %。
- ギャップ:
  - 重い破片（alpha、triton、ハイパー核）は hit .95〜1.00 で、ギャップはほぼない。
  - pi− は hit .35、最大ギャップの平均 21 µm。proton は .64 と 21 µm。
- ギャップで切った正解つきの線の覆う割合:

| ギャップの許容 | 4 µm | 10 µm | 20 µm | 30 µm | 無制限 |
|---|---|---|---|---|---|
| 全体 | .73 | .76 | .80 | .83 | .89 |
| pi− | .33 | .43 | .54 | .64 | .77 |
| proton | .64 | .68 | .72 | .76 | .86 |

  - pi− の .76 は、ギャップの補間に頼っている。10 µm 以下のギャップしかまたがないなら、上限は .43 程度。
- B' の段 1 の線分だけの採点（seg1）は実行中。

## 2026-12-13 16:16 JST 結果（Claude、fullscan）: 線の段の作り直し、1 回目（nagara30_A の 10 事象、76 本）

新規 module/seedfollow.py（格子なし、まとめた点の上での種 → 筒による伸長）:
- 筒は楕円で W_XY 2 / W_Z 6 µm。ギャップ 10 µm で伸ばし、40 µm 以上の線は 20 µm で伸ばし直す。
- 端は尤度で切り、刈り込む。採否は偶然の期待本数（Poisson の裾 × 種の数）。
- B' の折れ線の区間を提案として先に伸ばす折衷版（hy）もある。
- twoview_recall.py に、きれいな線だけで数える覆う割合（rec_clean。線自身の半分以上がその飛跡の上）を追加。設定 sf も追加。

B' の段 1 だけ（seg1、110 事象、3D 15°）: 覆う割合 .225（対照 .015）、はみ出し .17。統合後（base）は .260 と .47。→ 提案の元は統合後の折れ線にする。

比較（xy 15°・3 px・±2 スライス。括弧は 3D 15°）:

| 線 | 覆う割合 | きれいな線だけ | 対照 | はみ出し | 窓あたりの線分 |
|---|---|---|---|---|---|
| B' base | .443（.246） | .240（.157） | .041 | .53 | 4,808 |
| 新（sf） | .328（.165） | .254（.144） | .020 | .33 | 2,287 |
| 折衷（hy） | .348（.208） | .271（.168） | .025 | .38 | 2,324 |
| 正解つきの線 | .818（.685） | .798（.657） | .021 | — | — |

- B' が短い重い枝で勝って見えたのは、頂点を貫く橋渡しの線だった。LLHe6 のきれいな線だけの値は B' .00、sf .17、hy .20。
- 損失の内訳: 正解の点から種を始めた最良の線でも .36。種と重複除去ではほとんど落ちず、伸ばす段と、点の少なさで落ちる。
  - 短い重い枝（LLHe6 13 µm）は、6 px 格子のまとめた点が平均 2.8 個しかない。
- 試したが効かなかったもの: 筒の幅 3 µm、重複除去なし、W_Z 8 µm、白色化した PCA、尤度による端の切断、重い点（連続 3 スライス以上）の層での採否。
- z のずれ（hit と正解）: 飛跡ごとの中央値の分散 24 µm² のうち、事象間は 6、事象内は 20。hit 30 点以上の飛跡では標準偏差 2.9 µm。伏角との相関はなく、傾きの中央値は 1.00。正解の位置合わせの問題ではない。物差しは ±2 スライスのままにする。

読み:
- export の hit（6 px 格子）の上の線探しでは、B' と新方式・折衷は、きれいな線の覆いで同程度（.24〜.27）。新方式は、線分の数・対照・はみ出しが約半分。
- 正解つきの線（.80）との差の大半は、どの hit がその飛跡のものかを知っていることと、ギャップの橋渡し。正解なしでは、点の位置だけでは決まらない。
- 短い重い枝の情報は、6 px 格子の hit では足りない。画像（スライス stack）に戻る必要がありそう。

## 2026-12-13 16:31 JST 計画（Claude、fullscan）: 線の段の 110 事象比較と帰無データ（1）、画像での線探しの設計（2）

（1）
- twoview_recall.py に設定 hy（B' の折れ線を提案にした seedfollow）を足す。
- 110 事象で base / sf / hy を rec_clean つきで採点する。出力は results/twoview_recall_lines/（hits と base の折れ線はキャッシュへのリンク）。
- 帰無データ: 新規 scripts/line_null.py。
  - hit を xy で ±15 µm ずつ無作為に動かしたものに、B' / sf / hy を走らせる。
  - 長さ別の本数と総長を、実データと並べる。対象は v26 の事象の窓（20 事象）。
  - 出力は results/line_null/。
（2）
- 画像（スライスの重なり）での 3D の線探しを、Fable と設計する。まだ実装しない。

## 2026-12-13 16:47 JST 結果（Claude、fullscan）: 110 事象の比較、帰無データ、画像と hit の S/N

110 事象（xy 15°・±2 スライス。出力は results/twoview_recall_lines/tracks_xyangle.csv）:

| 線 | 覆う割合 | きれいな線だけ | 対照 | はみ出し | 窓あたりの線分 |
|---|---|---|---|---|---|
| B' base | .515 | .260 | .051 | .56 | 4,626 |
| 折衷 hy（≥ −1） | .348 | .257 | .022 | .39 | 2,229 |
| 新 sf（≥ −1） | .337 | .242 | .020 | .39 | 2,192 |

- 3D 15° では、きれいな線だけで base .150、hy .163、sf .141。
- 10 事象で見えた折衷の上積みは、110 事象では残らない。hit の上では、どの方式もきれいな線の覆いが同程度。

帰無データ（新規 scripts/line_null.py、20 事象）:
- 1 セル・連続スライスの区間ごとに、xy を ±15 / ±60 µm 無作為に動かした。

| 線 | ずらし | 20 µm 未満 | 20〜50 | 50〜100 | 100 µm 以上 |
|---|---|---|---|---|---|
| B' | ±15 | .90 | 1.56 | 1.94 | 1.79 |
| B' | ±60 | .82 | 1.66 | 2.15 | 2.04 |
| sf | ±15 | .29 | 1.09 | 1.71 | .87 |
| sf | ±60 | .21 | .73 | 1.33 | .75 |
| sf（≥ 2） | ±60 | .01 | .61 | 1.04 | .47 |

（値は帰無 / 実データの本数の比）

- 均した点群でも、実データと同じか、それ以上の数の長い線が出る。実データでは点が塊になっていて、空いた場所が多いぶん、偶然の線が少ない。
- 本数の比を「偽の割合」とは読めない。ただ、点の位置と密度だけで、実データと同程度の量の線が偶然できる、という意味になる。

画像と hit の S/N（新規 scripts/image_track_snr.py、20 事象）:
- 正解の区間で測った。光学濃度（40 px の背景で割る）の箱（長さ L・幅 W）から、±8 px 横の箱を引き、±2 スライスの最良を取る。hit 側は箱の中の hit の数。
- 帰無は無作為の位置・向き・スライス。
- L 20 px・W 2 px で、帰無の上位 1e-3 を越える割合:

| | LLHe6 | alpha | hyperHe5 | triton | proton | pi− |
|---|---|---|---|---|---|---|
| hit | 1.00 | .57 | .90 | .76 | .20 | .03 |
| 画像 | .33 | .33 | .40 | .30 | .07 | .01 |

- 帰無の裾は厚い（上位 1e-3 で 7〜9σ）。本物の背景飛跡が入っている。
- 素朴な箱の統計量では、画像は hit（Otsu + 分類器で雑音を除いたもの）に負ける。

連結成分の対案:
- export（weighted_grid_hits）の内部には成分の番号と、hit ごとの画素数 n がある。ただ、出力するのは (cx, cy, n) だけで、手元のキャッシュは n も落としている。
- 試すには、export に成分番号を足して作り直す必要がある。

## 2026-12-13 16:56 JST 結果（Claude、fullscan）: 画像の再試験と、偶然を抑えた動作点

Fable の助言（下の 2 点）に従った。

画像の再試験（scripts/image_track_snr.py --robust、20 事象。出力は results/image_snr_robust/）:
- 箱を線に沿って 4 つに分け、最小のコントラストを取る。
- 横ずれ ±4 px と角度 ±5° で最大化し、帰無にも同じ最大化をかける。
- 背景は 128 px タイルの中央値、横の箱は明るい側を使う。
- L 20 px・W 2 px で、帰無の上位 1e-3 を越える割合:

| | LLHe6 | alpha | hyperHe5 | triton | proton |
|---|---|---|---|---|---|
| hit | 1.00 | .29 | .60 | .51 | .13 |
| 画像 | .00 | .14 | .20 | .00 | .02 |

- 画像は素朴な箱のときより悪い。判断基準どおり、A（画像のフィルタ）は打ち切る。

偶然を抑えた動作点（scripts/line_null.py --mode rotate、10 事象）:
- 15 µm のタイルごとに、点群を中心の周りで無作為に回した帰無。
- 帰無の 20 µm 以上の線が 1 窓あたり N 本以下になる score の閾値を決め、110 事象のきれいな線の覆いを測った（xy 15°）。

| 帰無の線 / 窓 | 100 | 30 | 10 | 3 | 1 |
|---|---|---|---|---|---|
| sf の閾値 | 8.2 | 13.1 | 17.4 | 23.6 | 28.0 |
| sf のきれいな覆い | .080 | .057 | .037 | .024 | .016 |
| hy のきれいな覆い | .093 | .064 | .042 | .033 | .031 |

- 偶然の線を 1 窓 100 本に抑えても、位置だけの再現率は .1 未満。今の .25 は、偶然の線が支配する領域で得た値である。
- 但し書き: タイルの中の本物の飛跡片は、回しても残る。そのため帰無にも本物の線が少し混じり、閾値は厳しめに出ている。
- また、元の score の式（偶然の期待が 1 窓 0.01 本で score 2）は、実際より数桁甘い。

## 2026-12-13 17:14 JST 計画（Claude、fullscan）: ML セグメンテーションへの道と、export の作り直し

利用者の問い（笠置さんのコードを参考に ML のセグメンテーションが要るか）を、Fable と議論した。結論は「進む。ただし最大のリスクは合成と実物の差」。並行して次の 3 つを進める。

1. **export の作り直し**（fullscan、1 日）
   - hit ごとに、成分番号・画素数・濃さ（平均・最小）・成分の向きと細長さ（セル内の画素の PCA）・連続スライス数を残す。
   - 20 事象で、筒の中の向きがそろう点の数（n で重み）の S/N を、image_track_snr と同じ形で測る。これが ML の基準線になる。
   - 出力は results/export_rich/（予定）。
2. **0.507 µm/px・58 スライスの完全合成の依頼**（e07-g4-hypernuclei の相手のセッション）
   - 今ある完全合成（v19〜v24）は 0.289 µm/px だけ。labels.npz と grains.npz は必要。
   - 揺らぎ（にじみ・被写界深度・コントラスト・かぶりの密度・粒の大きさ・照明・スライス間隔 3〜4 µm）を広めに振る。
3. **合成と実物の飛跡の断面の比較**（横幅・濃さ・切れ目・深さの広がり）
   - その後、ML の最小実験に進む。
     - 入力: 2.5D（3〜5 スライス）。
     - 出力: 飛跡の確率と倍角の向き。
     - 教師: 中心線を幅約 3 px の帯で描く。見えない区間は正例にしない。2 値。
     - 埋め込み画像は、シグナルの画素だけを正例とする項に使う。
   - 評価: v26 で (3a) 向きつき S/N、(3b) 回転の帰無で較正した rec_clean。
   - 成否の基準（案）: 転移が合成の検証値の 8 割以上。proton の S/N .4 以上、alpha .8 以上。偶然の線 10 本/窓で rec_clean .25 以上。人手ラベルでの長さをそろえた AUC .7 以上。

但し書き:
- 画像の再試験の打ち切りで言えるのは、「手作りの箱は負けた」まで。LLHe6（約 16 px）には L 20 の小箱の最小値が不公平。
- hit 側の値も、1 回目と 2 回目で変わった（alpha .57 → .29）。2 回目は帰無にも横ずれと角度の最大化をかけたためで、標本は同じ 20 事象。

## 2026-12-13 17:22 JST 結果（Claude、fullscan）: export の作り直しと、向きつき hit の S/N

- module/matlab_export.py に export_hits_grid(rich=True) を足した。既定は変わらない。
  - 追加の列: 成分番号、成分の画素数、成分とセルの向きと細長さ（画素の PCA）、濃さの平均と最大。
- scripts/export_rich.py: 20 事象で実行し、最初の 4 列は既存の hit と全事象で一致した。出力は results/export_rich/。
- scripts/rich_hit_snr.py: 正解の区間と帰無は image_track_snr（素朴な版）と同じ。count は前回の hit の値を再現した。
- orient: 箱の中で、セルの向きが 15° 以内、かつ細長さ .5 以上の点の n の和。
- 帰無の上位 1e-3 を越える割合（count → orient）:

| L・W | LLHe6 | alpha | deuteron | hyperHe5 | triton | proton | pi− |
|---|---|---|---|---|---|---|---|
| 20・2 | 1.00 → 1.00 | .57 → .71 | .93 → .93 | .90 → .80 | .76 → .84 | .20 → .23 | .03 → .03 |
| 20・6 | .67 → .67 | .29 → .52 | .87 → .87 | .50 → .60 | .35 → .74 | .10 → .16 | .02 → .04 |
| 10・2 | .75 → .67 | .43 → .53 | .73 → .77 | .46 → .68 | .49 → .71 | .13 → .20 | .03 → .04 |

- 上位 1e-4 では、10・2 の LLHe6 が .08 → .42、triton が .08 → .38。
- 成分単位の向き（orient_c）は、セル単位より悪い。成分が背景の粒とつながるためと見る。
- 読み:
  - 向きは重い飛跡には効く（幅 6 で alpha .29 → .52、triton .35 → .74）。
  - 陽子と pi− には効かない。陽子と pi− の点は、まばらな丸い粒で向きを持たない。二値の点から取れる情報は、軽い粒子ではここで尽きる。
  - ML の基準線は、proton .23、alpha .71（L 20・W 2、1e-3）。Fable 案の成否基準（proton .4、alpha .8）は、この基準線から十分遠い。

## 2026-12-13 17:44 JST 結果（Claude、fullscan）: 向きつきの線探しと、陽子の上限試験

**向きつきの線探し**（scripts/oriented_lines.py、v26 110 事象、xy 15°）
- 入力は、rich export の細長いセル（細長さ .5 以上）だけ。
- module/seedfollow.py に Config.ang_tol_deg を足した。筒に入る点は、向きが線の xy 方向と 15° 以内のものだけにし、偶然の密度に一致の割合を掛ける。
- 帰無は、15 µm タイルの回転（点の向きも一緒に回す）。
- 偶然の線（20 µm 以上）を 1 窓 N 本以下に抑える閾値で、きれいな線の覆い:

| N | o2（筒 2 µm） | o3（筒 3 µm） | 従来の sf |
|---|---|---|---|
| 1 | .099 | .089 | .016 |
| 10 | .155 | .145 | .037 |
| 100 | .230 | .242 | .080 |

- N = 10 の o2 の粒子別: deuteron .62、triton .34、proton .25、alpha .17、hyperHe5 .07、LLHe6 .02、pi− .03（sf は .00〜.09）。
- 偶然を抑えた動作点で、再現率は約 4 倍になった。
- 短い重い枝（LLHe6、hyperHe5、alpha）は低いまま。LLHe6 は、まとめた点で約 2.8 個しかなく、点 4 個以上を要する線探しでは原理的に拾えない。頂点を中心にした探索の役目である。
- Fable 案の基準（重い飛跡で .3 以上）は、triton と deuteron だけ満たす。

**陽子の上限試験**（scripts/long_tube_snr.py、110 事象、雑音除去後の hit）
- 正解の 3D の経路（飛跡ごとの z のずれを補正）に沿って、xy 1.5 µm・±2 スライスの筒の中の hit を数えた。
- 帰無は、同じ形の線の回転と移動で、シグナルの 5 µm 以内は避けた。
- 帰無を事象ごとにまとめた生の数の分位で、越える割合:

| 長さ | proton 1e-3 / 1e-4 / 1e-5 | pi− 1e-3 / 1e-4 | triton 1e-3 / 1e-4 |
|---|---|---|---|
| 25 µm | .25 / .12 / .06 | .04 / .01 | .80 / .44 |
| 50 µm | .30 / .17 / .08 | .05 / .01 | .96 / .70 |
| 100 µm | .38 / .22 / .10 | .06 / .03 | 1.00 / 1.00 |

- 陽子は、経路を知っていても 100 µm で .22（1e-4）。目安の .6 に届かない。
- σ 換算（中央値 / MAD）は、整数で 0 の多い数では使えない。経験分布の p 値に直した。
- 雑音除去前の hit での同じ試験は、続けて実行中。

## 2026-12-13 17:59 JST 結果（Claude、fullscan）: 陽子の上限試験、雑音除去の前後と背景の差し引き

- 雑音除去前の hit（export_rich.py --denoise off、110 事象。出力は results/export_rich_raw/）でも、同じ上限試験をした。
- --side は、経路を ±5 µm 横にずらした 2 本の筒の平均を差し引く版。
- 100 µm で、帰無をまとめた分位を越える割合（陽子）:

| hit | 1e-3 | 1e-4 | 1e-5 | 陽子の中央値 / 帰無の中央値 |
|---|---|---|---|---|
| 除去後 | .38 | .22 | .10 | 69 / 8 |
| 除去前 | .52 | .25 | .11 | 109 / 28 |
| 除去後・横を差し引き | .41 | .22 | .11 | — |
| 除去前・横を差し引き | .53 | .29 | .10 | — |

- 分類器による除去は、陽子の分離をほとんど損ねていない（1e-4 で .22 → .25）。
- 横を差し引いても変わらない。帰無の裾は局所の濃さではなく、偶然に背景の飛跡と並んだ線から来ている。
- 陽子の区間は、hit の少ないものが多い（除去後、25 µm で下位 25 % は 3 個以下）。陽子の粒が見えていない区間が多い。
- 結論: 単一視野の二値の hit では、陽子と pi− は、経路を知っていても 1e-4 で 3 割に届かない。
- 未確認: 合成の陽子の描き方（粒の密度と濃さ）が実物に合っているか。合っていなければ、この結論は合成の性質である。

## 2026-12-13 18:02 JST 結果（Claude、fullscan）: 陽子の上限、帰無の取り直し（Fable の指摘）

- Fable の指摘: 前の帰無の裾は、本物の背景飛跡に重なった線で占められている。
- 取り直し 1（--null-rotate）: 帰無の線は、15 µm タイルを回した点群の上で数える。
  - 100 µm の分位は 1e-3 / 1e-4 / 1e-5 で 77 / 96 / 114 個（帰無の中央値 9）。
  - 陽子が越える割合は .44 / .34 / .27。
- 取り直し 2（--cover）: hit の数の代わりに、経路の 2 µm の区間のうち hit がある区間の数を数える（塊は 1 区間 1 回）。
  - 陽子（100 µm、50 区間）の中央値は 27、帰無の中央値は 6。
  - 越える割合（1e-3 / 1e-4 / 1e-5）は、除去後 .32 / .27 / .22、除去前 .47 / .34 / .17。
- 回した帰無でも、裾は厚い。塊（頂点の近くの重い飛跡の断片、ビーム、ゴミ）は回しても残る。長い基線の線探しも、同じ塊に出会う。
- まとめ:
  - 陽子は、経路を知っていても、1e-4 で越えるのは約 3 分の 1。区間の約半分にしか粒が写っていない。
  - 「原理的に無理」ではないが、単一視野で拾える陽子は 3 割前後が上限の見込み。
  - pi− は 1e-4 で .03〜.07 で、外す。
- 但し書き: 合成の陽子の粒の密度は、実物と未照合。ビーム飛跡で照合する（Fable 案）。
- 次: (a) 向きつき sf を本線にする。
  - スコアを「向きのそろった線素の n の和」にし、最小の点数を 2 にする。
  - 短い線の階級の帰無を見直す。15 µm タイルに収まる本物の短い線は、回しても残る。
  - そのうえで、twoview_recall（粒子別）と実視野で B' と比べる。
  - ML は保留。

## 2026-12-13 20:08 JST — 計画: 重みつきの向きつき sf、最小 2 点、短い線用の帰無

- module/seedfollow.py に opt-in の `Config.weighted` を足す。6 列目を重みとし、まとめた run ごとに足す。線の点数を W / w_mean に置き換え、連続版の Poisson の裾で採点する。既定の動作は変えない。
- scripts/oriented_lines.py の変種は o2、o2w（画素数 n で重みづけ）、o2m2（最小 2 点）、o2wm2（両方）。
- 帰無は rot15（従来）、rot5（5 µm タイル）、rot15shuf（rot15 のあと向きを点の間で入れ替え）の 3 つ。
- B' は折れ線の長さの切り（results/line_null_rot から求めた BASE_CUTS）で、sf は SF_CUTS で比べる。
- 入力は results/export_rich（110 事象）と results/twoview_recall_lines。
- 出力は results/oriented_lines_v2/{tracks.csv, summary.txt}。旧 results/oriented_lines は残す。

## 2026-12-13 20:40 JST — 結果と次: 重みつきの向きつき sf（v2）、v3 の計画

- results/oriented_lines_v2（110 事象）の rec_clean。帰無は rot15、切りは 1 窓あたり偶然の線（20 µm 以上）が 10 本の点。
  - B' .009、sf .037、o2 .155、o2wm2 .195。
  - 粒子別では LLHe6 が .02 → .12、hyperHe5 が .07 → .15、triton が .34 → .43。
- 偶然の線は、rot5 と rot15shuf のほうが rot15 より少ない。したがって rot15 が保守的な帰無。
- Fable の意見:
  - rot15 を本線にし、rot5 を楽観側の幅とする。
  - 同じ切りで、20 µm 未満の線の実と帰無の本数を報告する。
  - 帰無は偽の線の下限にすぎない。
  - 事象を偶奇に分け、ブートストラップで幅をつける。
  - 別の重みを試す前に、重みに上限をかける。
  - そのあと実視野に進む。3〜4 視野で rot15 の切りが成り立つかを確かめ、隣の視野での再現を A／B 側の ε と比べる。
- v3 の計画:
  - module/seedfollow.py に opt-in の `weight_pow` と `weight_cap` を足す。
  - oriented_lines.py の変種は o2、o2wm2、o2wcm2（中央値の 3 倍で頭打ち）、o2wsm2（平方根）。
  - 短い線と長い線の実と帰無の本数、偶奇の半分、ブートストラップを出す。
  - 出力は results/oriented_lines_v3。

## 2026-12-13 21:00 JST — v3 の結果と v4 の計画: 短い線に別の切り

- results/oriented_lines_v3 で、rot15 の切り（長い偶然の線が 1 窓 10 本）では、20 µm 未満の線は偶然の線が支配的だった。
  - 1 窓あたり帰無と実で、o2wm2 は 168 本と 108 本、o2 は 28 本と 37 本。rot5 でも同じ。
  - v2 で見えた短い枝の伸びは、偶然を抑えた結果ではない。
- 偶奇の半分はそろっている。o2wm2 の N = 10 で .169 と .222、ブートストラップの幅は .184〜.206。
- 上限つきと平方根の重みは、長い線の rec_clean を下げる（.166 と .185、対して .195）。
- v4 では、帰無の短い線も 1 窓 N 本以下になる 2 本目の切りを入れる。sf と B' は短い線を捨てて比べる。出力は results/oriented_lines_v4。

## 2026-12-13 21:15 JST — v4 の結果: 短い線も抑えると、重みは効かない

- results/oriented_lines_v4 の rec_clean。帰無は rot15、偶然の線は 1 窓あたり長い線 10 本と短い線 10 本。
  - o2 .146、o2wsm2 .146、o2wcm2 .138、o2wm2 .133、sf .037、B' .009。
  - 粒子別（o2）は LLHe6 .01、alpha .16、deuteron .61、hyperHe5 .07、proton .24、triton .32、pi− .03。
- 短い重い枝は、単独の線としては偶然と区別できない（look-elsewhere）。後で頂点に条件づけた探索が要る。
- 提案は次のとおり。Fable に相談中。
  - 線探しは o2（重みなし、最小 4 点）にする。
  - 次は実視野に進む。
    - VX/VY 21〜23 の rich export を作る。
    - rot15 の切りを実視野で校正する。
    - segment_repro で、再現を帰無・対照と比べる。
    - twoview の A／B 側から ε を測る。

## 2026-12-13 21:25 JST — 計画: 実視野での o2（real_oriented_repro.py）

- Fable も同意した。線探しは o2 にする。短い枝は、後で頂点に条件づけた探索に回す（重みはそこで試し直す）。
- 新しく scripts/real_oriented_repro.py を作る。対象は VX/VY 21〜23。VX22VY22 は分類器のラベルに使ったので除く。
  - extract: rich export を results/real_oriented/<stem>_rich.npy に書く。最初の 3 列を results/segment_eval/<stem>_hits.npy と照合する。
  - lines: o2 を実データと rot15 帰無で回し、視野ごとの計算時間とともに <stem>_lines.npz に書く。
  - score: 全視野をまとめた帰無から、twoview の窓の面積あたり N 本の切りを 1 つ決める（長短は別）。視野ごとのばらつきも報告する。segment_repro の照合で、実・帰無・ずらした対照の再現を長さの階級別に出し、repro.csv と summary.txt に書く。
- そのあと、同じ切りで twoview の A／B 側の ε を測る。

## 2026-12-13 21:15 JST — 注記: 上の 4 項目の時刻

- 上の 20:40、21:00、21:15、21:25 JST の見出しは、時計を確かめずに書いた。実際には、この順に 20:30〜21:15 JST ごろに書いた。内容は変わらない。
- 計画: ε を測るため、twoview の B 側（twoview_v26_nagara{30,80}_B、110 事象）の rich export を results/export_rich に作る。

## 2026-12-13 21:36 JST — 結果: 実視野での o2、twoview A／B からの ε

- results/real_oriented（8 視野）:
  - 全視野をまとめた rot15 の切りで、N = 10 のとき、1 窓あたり実 168 本、帰無 20 本（視野ごとの幅は 17〜24 本）。
  - 計算時間は 1 視野 16 秒。
  - 再現 R（N = 10）は、20〜50 µm .46、50〜100 µm .55、100 µm 以上 .65。対照は ≤.012、帰無はほぼ 0。
- results/twoview_epsilon（同じ切りと照合。B を A の座標に写した）:
  - 信号の ε は .68、.85、.89。
  - 同じ画像の背景の線は .46、.58、.64 で、実視野と一致した。
  - 純度 (R−c)/(ε−c) は .64〜.74。偶然は ≤12 %。
- o2 の 50 µm 以上の線の上の hit の比較（合成の信号 対 実物の背景）:
  - hit/µm 1.84 対 1.71、n 15 対 13。
  - 細長い割合 .73 対 .77、向きがそろう割合 .47 対 .47。
- 注記: results/oriented_lines_realcut_B/lines の B 側の線を、results/oriented_lines_realcut/lines にシンボリックリンクした。

## 2026-12-13 21:46 JST — 純度の推定の確認（Fable の 4 項目）

- real_oriented_repro.py に、次を足した。
  - pnull: タイルを乾板座標に固定し、重なる視野に同じ回転をかける帰無。
  - 線ごとの行（score つき）。
  - "loose": 相手側を N = 100 の切りにした照合。
- twoview_epsilon.py にも同じものを足し、加えて粒子別、score の 4 分位、hit 単位の A → B 再現を出す。
- N = 10 の結果:
  - pnull の偶然の線の再現は、同じ切りで .044 と .074、loose で .20。
  - 実視野の loose の R は、.54、.60、.68（20〜50、50〜100、100 µm 以上）。
  - R を score の 4 分位で見ると、実視野は .42 → .60、信号は .60 → .92。
  - 粒子別の ε は、proton .82〜.85、pi− .59〜.64。
  - hit の再現は、全体で .60、信号で .87。50 µm 以上の o2 線に沿うと、信号の中央値は .985、背景の中央値は .82（二峰的）。
- ε_chance = .07 とした純度は、.64、.62、.70。下限寄りの推定で、ε はやや高めと見られる。

## 2026-12-13 22:05 JST — 結果: 再現しない線は視野の端にある

- 新しく scripts/twoview_hit_support.py を作った（出力は results/twoview_hit_support）。
- 向きつきの hit の裏づけ（対照は .03）:
  - 背景の線は二峰的で、低い山は端にある。裏づけ < .5 の割合は、端から 100 px 以内で .83、300〜600 px で .23。
  - 信号の線は、端でも落ちない。合成には、端での劣化がない。
  - 内部で裏づけ .5 以上を通る割合は、背景 .77、信号 .86。
- 線単位の R を端からの距離で見る:
  - 実視野 .29、.49、.68。
  - twoview の背景 .24、.42、.64。
  - 信号 .88、.68、.74。
- 内部の純度は約 .8〜.9（幅 ±.1）。
- 端の線が、片側だけ写る本物か、端の偽かは、未確定。運用では、自分の視野の端から 300 px 以上で検出した線だけを採る。
- Fable は報告に同意した。次は、どちらもユーザーの了承が要る。
  - 人の判定（おとりつきの盲検、端の層つき）。
  - 全 2,000 視野の本走（N = 100 の切りで、score、端からの距離、rich export を保存）。

## 2026-12-13 23:59 JST — 計画: 全視野の o2 本走と線の盲検判定（どちらもユーザーが了承）

- 新しく scripts/fullscan_oriented.py を作る（担当）。
  - 入力は AREA00 IMAGE00_AREA00 の 2,025 視野。
  - 出力は results/fullscan_oriented。中身は views/<stem>_rich.npy、views/<stem>_lines.npz、classifier.pkl、manifest.json、cuts.json、lines.parquet、views.csv、summary.txt。
  - 視野ごとに、rich export と、o2 の実の線・rot15 の帰無の線を作る。保存するもの:
    - 切る前の全線分
    - 点の所属（rich export の行番号）
    - ステージの x、y、z と、乱数の種
  - 分類器は 1 回だけ学習して保存し、そのハッシュを manifest に記録する。
  - BLAS のスレッドは 1 に固定する。
  - 書き込みは原子的にし、再実行では途中から再開できるようにする。
  - 切りは、合わせた帰無から N = 100、30、10 で決める。学習ラベルのある視野には、印をつける。
- module/seedfollow.py に、opt-in の segments(detail=True) を足す。
  - 線分ごとに、線の番号、点数、所属の点を返す。
  - 既定の出力は変わらない（VX21VY21 で確認済み）。
- 本走の前に、試走を results/fullscan_oriented_pilot で行う。
  - 対象は 20 視野（以前の 9 視野と、面の隅・中央）。
  - 確かめること: results/real_oriented との一致、worker あたりのメモリの山、止めてからの再開。
- 判定（本走の後）:
  - 実の o2 の線を約 200 本。
  - うち約 2 割は、おとりにする。視野ごとの rot15 の帰無の線を同じ切りで取り、長さ・伏角・深さ・端からの距離を実の線にそろえる。
  - 別の層として、N = 100 の切りを通らない線を約 20 本入れる。任意で、v26 の既知の信号の線を 10〜15 本入れる。
  - 集計の方法は、回答を見る前に決めておく。
  - key は手元だけに置く。

## 2026-12-14 00:18 JST — 試走は合格。本走を開始。判定の設計と集計は、回答の前に固定する

- 試走（results/fullscan_oriented_pilot、20 視野）:
  - 実の線と rich export は、results/real_oriented と完全に一致した。
  - 止めてからの再開も、問題ない。
  - メモリは、spawn の 20 並列で RAM 28 GB、GPU 9.3 GB。
  - 視野ごとの品質表は、面の全体で均一だった。
- 本走は 00:09 に開始した（results/fullscan_oriented、commit ea3a521、約 6 時間）。
- support の段を足した（実視野の hit の裏づけ。組ごとに深さのずれを補正する）。
  - 試走の内部では、orepro の中央値 .61、対照 .034、< .5 の割合 .30 で、twoview の .30 と一致した。
- 判定の組（scripts/label_lines.py。results/label_lines/key.csv は手元だけに置き、見せない）:
  - 内部は 8 層 × 15 本。
    - 20〜50 µm は、裏づけ（< / ≥ .5）× score（hi は N10 を通る、mid は N30 を通るが N10 は通らない）。
    - 50〜100 µm と ≥ 100 µm は、裏づけだけで分ける（長い線はほぼ全部が N10 を通るため）。
  - 端（自分の端から 300 px 未満）は 40 本。
    - 相手の視野が中央寄りに見て、裏づけが低い: 15 本
    - 相手の視野が中央寄りに見て、裏づけが高い: 15 本
    - 相手の視野も端で見る: 10 本
  - 切りの下（20〜50 µm で、N30 を通らない）: 20 本。
  - おとり:
    - rot15 の帰無の線（N30 を通る、20〜50 µm）: 40 本。長い帰無の線はほとんど無いため、この長さだけ。
    - 実の長い線を、同じ視野の無作為な位置に移したもの（shift）: 12 本。
  - 再提示は 20 本で、50 枚以上あけて出す。
  - 練習用に 5 枚を別に作り、集計しない。
  - 線は、乾板座標で互いに 30 µm 以上離す。学習ラベルのある視野は除く。
- 集計（ここで固定する）:
  - 2 つの量を出す。
    - P_track:「飛跡」と「はみ出し」を本物と数える。
    - P_clean:「飛跡」だけを本物と数える。
  - それぞれ 3 通りに出す。
    - 厳密な下限:「不明」を偽に入れる。
    - 中央の推定:「不明」を分母から除く。
    - 厳密な上限:「不明」を本物に入れる。
  - 「不明」の割合は、層ごとに出す。2 割を超える層は、弱く読む。
  - 純度は、層ごとの母集団の本数で重みづけする。
    - N10 は hi の層、N30 は hi と mid の層で出す。
    - 20 µm 未満の線は、対象外。
  - 区間は、層ごとに Jeffreys の区間を使う。重みづけした合計は、Beta から乱数を引いて合成する。
  - おとりの「飛跡」率 f は、帰無と shift で別々に出す。
    - f が .1 以下なら、補正せずに f を併記する。
    - f が .1 を超えたら、補正値 (p_obs − f)/(1 − f) を主の値にし、判定の信頼性に注記を付ける。
  - 端の層は、内部の層と比べる。内部の側は、端の層と同じ長さの配分に重みづけする。
  - 裏づけの効きは、裏づけの低い側と高い側の純度の差で見る。.25 程度より小さい差は、今回の標本では結論できない。
  - 再提示の一致率が .8 を下回ったら、誤差を広げて報告する。
  - 予測: 内部の P_track の中央の推定は、.8〜.9 の付近。区間が .75〜.95 と重なれば、確認とする。
    - 低かった場合は、再現する偽の線（塊のつなぎなど）がある。
    - 高かった場合は、ε を過大に見積もっていた。

## 2026-12-19 21:15 JST — o2 本走: support 完了、判定用の画像ができた、視野間の残差の地図を計画

- `fullscan_oriented.py support` 完了: 長い線 4,422,141 本のうち 4,279,511 本で照合。dz0 の中央値 −0.5 µm。
  内側（両視野で端から 300 px 以上）1,857,675 本: orepro 中央値 .615、対照 .036、.5 未満 .283（試走 .30）。
  それ以外 2,564,466 本: 中央値 .472、.5 未満 .510。
- `label_lines.py sample`＋`render`: 252 枚（別々の線 232＋再掲 20）を `results/label_lines/crops/` に、練習 5 枚、
  手引き `results/label_lines/INSTRUCTIONS_ja.md`。層: int 120、edge 40、sub 20、decoy 40、shift 12。
  標本・orepro v1・切りは凍結。補正後の裏づけ（v2）は別の列として足す。
- ユーザーから FEDRA（OPERA）は参考になるかと質問。Fable の優先順: (b) 視野間の位置合わせの残差と補正、
  (c) 重なった視野の重複線のまとめ、(a) 箱の代わりに χ² 照合、(d) EdbVertex を設計の参考、(e) OPERA の偽物の見積もり（後回し）。
  端の線は面積比どおりの数（.49〜.56 対 .50）見つかるのに裏づけが半分になる → 画質の劣化だけでなく幾何（歪曲、像面の湾曲）の疑い。
- 次（自分のファイル: 新しい `scripts/view_residual_map.py`、出力 `results/view_residual_map/`）: 隣の視野の組（右と上）を
  無作為に選び、視野 A の細長い hit を緩い箱で B に照合し、画像位置の 8 × 8 格子ごとに残差（dx, dy, dz − dz0）の中央値、
  照合率、40 µm ずらしの対照を出す。残差が平らで照合率だけ落ちる＝劣化、残差が端で増える＝幾何（補正できる）。
  裏づけのない 14.2 万本の場所も確認する。読むのは `results/fullscan_oriented/views/` だけ。

## 2026-12-19 21:19 JST — 端についての結果と、回答を見る前に宣言する副次の解析

- view_residual_map: 幾何は原因ではない（xy の系統 ≤ 1.5 px、dz ≤ .5 µm）。1 視野の統計: hit の密度は角で 1/4、端に向かって
  細長い hit が動径にそろう（収差）。端から 100 px 未満で端に平行な線はほぼ再現しない（orepro 中央値 .12、.5 未満 .91）＝人工物。
  端から 512 px 以上の長い線で、接線/動径の密度比 .78（中央のセルは .96）。これを効率の向きの系統として、合成の効率の主張に添える
  （合成には収差がない）。
- 回答を見る前に宣言（2026-12-14 の主解析は変えない。内部の P_track .8〜.9 の予測も同じ。層は引き直さない）:
  - 探索的: 内部の P_track を、動径寄り（動径から 45° 以内）と接線寄りに分ける。片側 30〜40 本ほどで、.25 未満の差は分解できず、
    差がなくても「同じ」とは読まない。
  - 端の層を、記録済みの距離（100 px 未満 / 100〜300 px）と向き（動径 / 接線）で事後に分ける。
  - 予測: 端から 100 px 未満で端に平行、裏づけの低い線は、大半が not_track。
  - 環 1〜2 の動径の線には最大 2 割程度の過剰がある。偽か、拾いやすくなった本物かは、ラベルまで保留。
- 次は重複のまとめ (c)。自分のファイル: 新しい 、出力 。
  代表は最も中央寄りの検出。自分の端から 100 px 未満の線は目録から外す（ファイルは残す）。端の視野にだけあり、同じ場所を中央寄りで
  見る視野に無い線は捨てずに印を付ける。外周では中央寄りの検出で覆われた面積の地図を分母にする。重複の整理だけで、視野の境目で
  切れた長い飛跡の断片のつなぎは後の段。数は「線分の数」で「飛跡の数」ではない。
- export の次の版への覚え: 画像の縁 100 px の hit を除く。前処理の縁の扱いを確認。各視野で上側の hit の密度が下側より低い（照明か傾き）。
- 上の項の訂正（シェルの引用で名前が 2 つ抜けた）: 自分のファイルは `scripts/merge_views.py`、出力は
  `results/fullscan_oriented/catalogue.parquet`。

## 2026-12-19 21:30 JST — 重複のまとめ完了（merge_views.py）、次は頂点に条件づけた短い枝

- merge_views.py（2.4 分）: 6,629,021 本。より中央寄りの線に覆われて落とした線 2,545,616、残り 4,083,405、中点が端から 100 px 未満で
  外した線 676,130、目録 3,407,275（N100）。
- 主の目録（Fable と合意）: in_tile＝中点が自分の視野のタイル（1 か所 1 視野、端から約 530 px 以上）。N10 で 1,049,552 本
  （長い線 923,463）、1 視野 518 本。和集合と border_only（N10 で .222）は副次。どれを使うかはラベルの後に決める。
- 確認: in_tile の線どうしのつながり（.2 以上）3.0 %、タイル外の線に覆われて落ちた in_tile の線 2.0 %。同じタイルの帰無の線（N10）
  から、偶然の割合は長い線 .058、短い線 .570（N10 の短い線は大半が偶然）。
- 300 px 以上で見られる面積は乾板の 97.4 %。
- 最初に試した推移的な束ねは、長い線と隣の視野の断片を鎖にした。視野の境目の断片をつなぐ段の出発点として記録する。
- 本数を報告するときの注意: 線分の数で飛跡の数ではない。平らで濃い 20 µm 以上の線に偏る（合成のきれいな覆い約 .15、向きの系統
  512 px 以上で接線/動径 .78）。純度はラベルまで暫定。N10 に N30・N100 を併記。単位面積あたりで、外周と分類器の学習視野を明記。
- 次（Fable）: 頂点に条件づけた短い枝の探索。まず上限として、v26 の正解頂点と正解でない候補（B' の暗さ上位、o2 の線 2 本の収束点）
  を比べる。星探しの教訓（中心の最大化を両側に同じく、帰無は正解でない候補、偶然は向きの入れ替えかタイル回転で較正、事象で分割、
  T1/T2/T3 で層別、運用の K で事象単位の指標、濃さの重みは使わない）を最初から入れる。走らせる前に計画を書く。

## 2026-12-24 14:10 JST — 計画: 頂点に条件づけた短い枝、まず上限から

- 自分のファイル: 新しい `scripts/vertex_prongs.py`、出力 `results/vertex_prongs/`。読むのは `results/export_rich/`（v26 twoview の
  nagara30_A と nagara80_A、110 事象）、`results/sim_eval/`、v26 の正解、`results/oriented_lines_realcut/lines/` の o2 の線。
  新しい描画、実視野の走行、別リポジトリへの書き込みはしない。
- 統計量: 細長い hit（細長さ .5 以上、スライスをまとめたもの）のうち、中心から 4〜25 µm で、向きが動径から 15° 以内（x, y）のものを、
  細い筒の射線ごとの腕（連続して埋まった長さ）にまとめる。特徴量は、2 番目と 3 番目に長い腕、反対向きでない 2 番目の腕、
  反対向きの組をまとめた後の 3 番目、上位 3 本の長さの和。濃さの重みは使わない（合成は実物より薄い）。
- 中心の最大化（x, y ±6 µm、±2 スライス）は、正解頂点と候補で同じ。偶然は、窓の中の細長い hit の向きを入れ替え、同じ最大化をかけて測る。
  生の値と、入れ替えの平均を引いた値の両方を出す。同じ中心での、向きなしの前回の星を基準として並べる。
- 負例: 正解でない候補（A＋B' の暗さ上位 3000）。第 2 の母集団として、o2 の線 2 本の収束点。
- 分割: 偶数番の事象で特徴量を選び、奇数番で評価する。層は cand_ceiling と同じ T1 / T2 / T3。指標は、正解でない候補の上位
  10 %、1 %、.1 % を超える正解頂点の割合と、1 視野あたり K = 2、16、256 での事象単位の再現率（T1/T2、暗さと並べる）。
- 走らせる前に固定する判断: 奇数番の事象、正解の位置での T1+T2 が、上位 1 % に入る割合で決める。.30 以上なら順位づけに進む。
  .10 未満ならこの統計量は打ち切る。間なら相談する。T1 だけの値は出すが、判断には使わない。
- ラベルは未着。標本は凍結のまま。

## 2026-12-24 14:22 JST — 頂点に条件づけた短い枝: 固定した基準で打ち切り

- vertex_prongs.py、110 事象、負例の候補 43,871 個。奇数番の T1+T2 の正解頂点（n 96）が上位 1 % に入る割合: 向きあり .01、
  入れ替えとの差 .00、向きなしの星 .02、向きの入れ替えだけ .03。基準の .10 未満なので打ち切る。向きは、入れ替えの水準に何も足さない。
  全体のわずかな差（AUC .70 対 入れ替え .69）は、局所の hit の密度による。o2 の線 2 本の収束点を負例にすると、さらに悪い。
- 陽性対照（prong_control.py、正解の枝 881 本、正解の中心と方向、最大化なし）: 理想の hit を足すと .96 埋まる（実装は正しい）。
  実際の hit では .19、でたらめな方向は .03（重い枝 .30、proton .10、pi- .03）。筒を広げる（2 µm、8 µm、30°）と重い枝は .64、
  でたらめは .19。中心と方向が分かれば信号はあるが、405 個の中心と全方位の最大化で埋もれる（負例の 2 番目の腕は 21 µm 中 13.6 µm）。
- 筒の走査は、判断の後の診断。同じ事象で統計量を選び直すことはしない。次の一手は Fable と相談中。

## 2026-12-24 14:24 JST — 計画: 線を起点にした枝、因子 1（o2 の線が正解頂点を通る割合）

- Fable は打ち切りと、長い線を起点にする案に同意。目標の母集団は「o2 の線が頂点を通るか、頂点で終わる事象」。
  最終の再現率＝被覆 × 枝の検出率なので、別々に測る。
- 因子 1: 新しい `scripts/line_coverage.py` → `results/line_coverage/`。v26 の 110 事象、保存済みの o2 の線（本走の N = 30 の切り）。
  線からの垂直距離が xy 3 µm 以内、深さ 8 µm 以内で、足が線の上か、端の先 10 µm までにあれば「被覆」。足が端から 10 µm 以内なら
  「終わる」、それ以外は「通り抜ける」。対照は、頂点を 8 方向に 40 µm ずらしたもの。
- 今固定する基準（生の値、事象単位、T1/T2 の頂点を 1 つ以上被覆）: .40 以上で続行、.20〜.40 は因子 2 が強い場合だけ、.20 未満で打ち切り。
  頂点単位（T1+T2）も併記（目安 .30 / .15）。対照が被覆の 1/3 を超えたら、半径が緩すぎるとして無効。
- 因子 2（因子 1 を通った場合だけ）: 線から 20° 以上離れた枝。中心は線に沿って ±10 µm、±2 スライス。広い筒（2 µm、8 µm、30°）を主、
  細い筒を副とする（全事象の陽性対照を見た後の選択）。負例は実視野の in_tile の o2 の線の端。上位 1e-2 で .30 以上かつ 2e-3 で .15 以上なら
  続行、1e-2 で .10 未満なら打ち切り。B 側は副次の確認で、独立ではない。

## 2026-12-24 14:25 JST — 因子 1 は通過（.77）、因子 2 の細部を固定

- line_coverage.py: T1/T2 の頂点を持つ 99 事象の被覆 .77 [.73, .81]、対照 .11 → 続行。頂点単位は T1 .70、T2 .54、T1+T2 .61
  （対照 .07）。頂点のうち「終わる」.54、「通り抜ける」.16。
- 因子 2: 新しい `scripts/line_prongs.py` → `results/line_prongs/`。中心は線の端（正解側は、いちばん近い被覆線の端。通り抜ける場合は
  垂線の足で、これは甘い条件）。点数は、線の両方向から 20° 以上離れた 1 本の筒で、向きの合う hit が埋めた動径の刻み（4〜25 µm の 7 個）の
  割合の最大値。同点は筒の中の hit の数で分ける。負例は、in_tile の目録の線（N = 30 の切り）を実視野 40 × 250 本、両端で 20,000 個。
  両側で同じコードと格子。判定は上で固定した基準、広い筒、被覆された T1+T2。
  参考に、細い筒、同じ合成の窓で正解の頂点から離れた線の端、1 視野あたり K 件での事象単位の再現率も出す。

## 2026-12-24 14:26 JST — 線を起点にした枝: 線は頂点に届くが、枝は見分けられない（打ち切り）

- 因子 1（line_coverage.py）: T1/T2 の頂点を持つ 99 事象の .77 で、o2 の線（N = 30）が頂点を通るか、頂点で終わる（対照 .11、基準 .40）。通過。
- 因子 2（line_prongs.py）: 被覆された T1+T2 の頂点 114 個を、実視野の in_tile の線の端 20,000 個と比べた。広い筒（主）で上位 10 % / 1 % /
  .2 % に入るのは .19 / .00 / .00 → 打ち切り（基準は 1 % で .10 未満）。細い筒は .20 / .04 / .00。合成の窓の頂点から離れた線の端を
  負例にしても同じ。
- 広い筒は飽和している: 平均の点数は、実視野の線の端で .96、正解で .97。事象単位の K = 256 の .24 は、偶然と変わらない
  （1 視野 1,319 個の端のうち 256 個なので、端 1 個で .19）。
- まとめ: 線は T1/T2 の事象の .77 に届くが、中心を自由にしても、線の端に固定しても、短い枝は今の hit では背景と区別できない。
  同じ事象で、筒や閾値を選び直すことはしない。

## 2026-12-24 14:27 JST — 計画: 線の組だけから頂点を探す（収束点）

- Fable: hit の段での短い枝の探索は、終わりにしてよい。残る確認は、line_prongs のコードに理想の枝を通すこと（`--control`）。
- 新しい `scripts/line_pairs.py` → `results/line_pairs/`。読むのは、保存済みの v26 の o2 の線と、in_tile の目録（N = 30 の切り）だけ。
- 収束点: 2 本の線の最近接の点が、xy 3 µm 以内、深さ 8 µm 以内、なす角 20〜160°、2 本とも線に沿って 10 µm 以内に端がある（V 字）。
  1 本が終わり、もう 1 本が通り抜ける形（T 字）は別に数える。6 µm 以内の点はまとめる。正解との一致は、T1/T2 の頂点から xy 6 µm、深さ 10 µm 以内。
- 測るもの: v26 の事象単位の再現率（99 事象、対照は頂点を 8 方向に 40 µm ずらす）、実視野の 1 視野あたりの V 字の数、偶然（組の 2 本目を
  40 µm ずらす）、拾った事象のうち暗さの上位 256 に入らない割合。
- 今固定する基準（V 字）: 再現率 .25 以上かつ 1 視野 50 個以下なら続行（10 個以下なら強い続行）。再現率 .10 未満、または .25 未満で 200 個を
  超えるなら打ち切り。その間は、拾った事象の .5 以上を暗さが落としている場合だけ、2 段目の並べ替えを前提に続行。対照が再現率の 1/3 を超えたら無効。
  10 µm は結果を見て動かさない。実視野の収束点は本物の反応を含むので、個数は偽の数ではない。

## 2026-12-24 14:29 JST — 線の組だけから頂点を探す: 中間の判定、2 段目の並べ替えを前提に続行

- line_prongs.py の陽性対照（`--control`）: 理想の枝 200 本は、すべての刻みを埋めた（1.01、1.01）。因子 2 の打ち切りは、実装の誤りではない。
- line_pairs.py、V 字（2 本とも、点から 10 µm 以内で終わる）: 事象単位の再現率 .26（99 事象中 26、対照 .01）。頂点単位は T1 .17、T2 .20。
  実視野の in_tile では 1 視野 84.8 個（標準偏差 18.2）、偶然（片方の線を 40 µm ずらす）は 38.2 個。
  拾った 26 事象の .77 は、暗さの上位 256 に入らない（暗さだけで .28、和集合で .48）。
- 判定: 再現率は .25 以上だが、1 視野 50 個を超えるので「その間」。暗さが落としている割合が .5 以上なので、2 段目の並べ替えを前提に続行。
  99 事象なので、.26 が .25 を確かに超えているとは言えない。T 字は再現率 .12、1 視野 101.5 個、偶然 58.3 個。

## 2026-12-24 14:31 JST — 計画: 偶然を超えた V 字の中身（実視野だけ）

- Fable: 実の組とずらした組の尤度比で除けるのは、85 個のうち偶然の 38 個だけ（最大 1.8 倍）で、折れた 1 本の飛跡をむしろ押し上げる。
  先に、超過分（実 − ずらし）の分布を、v26 の正解を使わずに見る。
- 新しい `scripts/line_pair_excess.py` → `results/line_pair_excess/`。実視野の in_tile 全部。V 字ごとに、2 本の腕（点から外向き）のなす角、
  短いほうの長さ、端の距離の大きいほう、両方から 20° 以上離れてそこで終わる別の線の数。別の線の偶然は、全部の線を 40 µm ずらして数える。
- 角度の切りは、実視野の超過だけで決める: 140〜160° の超過/偶然が、60〜120° の 1.5 倍を超えたら、20〜140° に限る。
- その後の並べ替えの基準（v26 で拾えた 26 事象、閾値は実視野で決める）: 1 視野 K = 8 個で、9 事象以上なら続行、5 事象以下なら打ち切り、
  6〜8 は弱い効果。K = 2 は併記だけ（5 事象以上なら強い）。式は 1 つ、評価は 1 回。隣の視野での裏づけは主の式に入れない。
  252 枚の線の判定が戻るまで、ユーザーに追加の判定は頼まない。

## 2026-12-24 14:33 JST — 偶然を超えた V 字の大半は、ほぼ平行な 2 本

- line_pair_excess.py、実視野 2,025、1 視野 84.8 個（偶然 38.2）。腕のなす角ごとの超過/偶然: 20〜40° 5.5、40〜60° 1.2、60〜80° .29、
  80〜100° .06、100〜120° .30、120〜140° 1.1、140〜160° 3.2。1 視野 46.5 個の超過のうち、20〜40° と 140〜160° で 30.2 個、60〜120° は 4.4 個だけ。
  読み（目では未確認）: 頂点ではなく、1 本の飛跡の二重検出、折れ、断片。
- 固定した規則では 20〜140° に限る。ただし規則は 20〜40° の超過を想定していなかった。下限は未決で、v26 の角度を見る前に決める。
- 1 点で終わる線の合計の本数: 3 本以上が 1 視野 5.87 個（偶然 2.22）、4 本以上 .59（.20）、5 本以上 .106（.019。乾板全体で約 215 個、偶然 38 個）。
  太い飛跡の二重検出でも本数は増えるので、同じ注意が要る。
- line_pairs.py を整理した（pairs()、real_jobs()）。結果は同一。

## 2026-12-24 14:35 JST — V 字の並べ替え: 式を 1 つに固定し、評価は 1 回。星の目録は別にする

- v26 の角度や順位を見る前に固定。新しい `scripts/line_pair_rank.py` → `results/line_pair_rank/`。
  - 腕のなす角 40〜140° の V 字だけを使う（実視野の超過が対称なため）。2 本の端の距離の和が小さい順。6 µm 以内は、上位を残してまとめる。
  - 分岐（実視野だけで決める）: 40〜140° に限り、大きいほうの端の距離の超過/偶然が、0〜4 µm で 6〜10 µm の 1.5 倍に届かなければ、
    端の距離は偶然を見分けないとして、2 本の xy の最近接の距離の小さい順に替える。
  - 閾値 s_K は、実視野で 1 視野 K 個になる値。基準は変えない: v26 で拾えた 26 事象のうち、K = 8 で 9 以上なら続行、5 以下なら打ち切り、
    6〜8 は弱い効果で続行しない。無作為なら約 26 K /（1 視野の点の数）。K = 2、32 と、暗さとの和集合は併記。
- 星の目録は、この判定とは別。新しい `scripts/line_stars.py` → `results/line_stars/`。同じ視野で、向き 20° 以内、横 3 µm 以内、深さ 8 µm 以内、
  短いほうの長さの半分以上が重なる線は、1 本の飛跡とみなす（score の高いほうを残す）。腕は、点で終わる線を score 順に採り、採った腕の全部から
  20° 以上離れたものだけ。向かい合う腕（160° 以上）は通り抜けの印。通り抜け 2 組だけの点は交差。
- その後、星を約 30 個と 20〜40° の組を 10 個切り抜き、Claude が見て当たりを付ける。基準になる判定ではない。

## 2026-12-24 14:37 JST — V 字の並べ替えは打ち切り。腕 5 本以上の点は、多くが本物の星

- line_pair_rank.py（評価は 1 回）: 40〜140° に限っても、端の距離は偶然を見分ける（超過/偶然は 0〜4 µm で .96、6〜10 µm で .52）ので、
  距離の和の順にした。1 視野 49.2 個。26 事象のうち 22 が角度の切りに残る。K = 8 で 26 事象中 5（無作為 4.2）→ **打ち切り**。
  K = 2 で 1（1.1）、K = 32 で 16（16.9）。線の組の幾何だけでは、v26 型の事象を上位に並べられない。
- line_stars.py: 二重検出を除くと、線は 1 視野 660 → 573 本。腕が 3 / 4 / 5 / 6 本以上の点は乾板全体で 16,401 / 1,277 / 154 / 23 個、
  偶然は 3,872 / 233 / 13 / 1 個。近い点をまとめると 15,203 / 1,178 / 137 / 22 個。
- star_sheets.py の切り抜きを Claude が見た（最小値投影を 1 回見ただけ。盲検ではなく、基準になる判定ではない）。
  腕 6 本以上: 22 個のうち、はっきりした星 17、星らしい 3（6、8、17）、星でない 2（7、9）。腕 5 本: 8 個のうち 5 個がはっきりした星。
  20〜40° の組: 10 個に星はなく、約 5 個は 1 本の飛跡の上、残りは不明。無作為な場所: 10 個とも、中心に星はない。

## 2026-12-24 14:38 JST — 計画: 星の目録を、既知の星と既存の候補に照らす

- 新しい `scripts/star_check.py` → `results/line_stars/check.txt`、`stars_plate.parquet`。既知の星は、目視で good とされた 70 個
  （real_vertices_good_v6.csv）。A の候補から選ばれたので、値は「A で見つかった good の星のうち、o2 の目録にも入る割合」で、
  真の再現率より高めに出る（どちらの方法も、平らでまっすぐな枝の多い星を拾いやすい）。
- 見る前に固定: 一致は乾板上で xy 10 µm、深さ 15 µm。腕 3 / 4 / 5 本以上ごとに、Wilson の 68 % 区間つき。対照は既知の星を 40 µm ずらす。
  分類器の学習に使った視野を除いた値も出す。逆向きに、目録の星のうち、10 / 30 µm 以内に A も B' の暗さ上位 770 もないもの、
  視野の暗さの上位 16 / 256 に入らないものを数える（同じずらしの対照つき）。打ち切りの基準は置かない。目安は、4 本以上で .5 以上。
- 腕 4 本の点（交差を除く）の下見: 40 個＋40 µm ずらしたおとり 10 個を、スクリプトで混ぜる。判定を書き終えるまで鍵は見ない。
  Claude の下見であり、基準になる判定ではない。

## 2026-12-24 14:39 JST — 星の目録 v2: 線は視野全体から取り、星の位置で受け持ちを決める

- v1 に入る既知の星は、4 本以上で .06、3 本以上で .17（箱を 10〜30 µm に変えても同じ）。既知の星で終わる線は平均 1.9 本（対照 .16）、70 個中 22 個は 0 本。
  v1 は in_tile の線（中点がタイルの中）だけを使うので、タイルの境目に近い星は腕を失う。
- `line_stars.py --whole` → `results/line_stars_whole/`: 視野の N = 30 の線を全部使い、星が自分の視野のタイルにあれば残す。腕の規則は同じ。
  同じ既知の星で v1 と並べて報告する。したがって、この選択は既知の星と独立ではない。

## 2026-12-24 14:45 JST — 星の目録: 純度はそこそこだが、既知の星の大半を落とす

- 既知の good の星（A で見つけた 70 個）が目録にも入る割合: 腕 3 本以上 .17 [.13, .22]、4 本以上 .06 [.04, .09]、5 本以上 .04 [.02, .07]。
  対照は .004 以下。目安の .5 に遠く届かない。箱を緩めても大きくは変わらない（30 / 60 µm で .23）。
  視野全体の線を使う版（`--whole`）でも 3 つの値は同じで、4 本以上の点が 18 % 増えるだけ。タイルの境目は原因ではなかった（予想は外れ）。
  読み: 星で終わる線がそもそも足りない（1 個あたり平均 1.9 本、対照 .16。70 個中 22 個は 0 本）。
- 交差を除いた星: 4 本以上 1,047 個のうち、10 / 30 µm 以内に A も B' もないもの 290（.28）、暗さの上位 256 に入らないもの 819（.78）。
  5 本以上 137 個では 11（.08）と 74（.54）。本物の星かどうかは、下見しかしていない。
- 腕 4 本の点の盲検の下見（判定を保存してから鍵を見た。Claude の判定）: 40 個のうち、はっきりした星 12、星かもしれない 5。おとりは 10 個中 0。

## 2026-12-24 14:47 JST — 計画: 既知の星に線が届かない原因と、過去の判定による純度

- 新しい `scripts/star_causes.py` → `results/line_stars/causes.txt`。既知の星を向く in_tile の線（N = 30。xy 5 µm 以内、深さ 15 µm 以内、
  延長は 50 µm まで）を分ける: そこで終わる（近い端が 10 µm 以内）、手前で止まる（10〜50 µm 手前）、通り抜ける。対照は星を 40 µm ずらす。
  手前で止まる線と通り抜ける線を足すと、20° 以上離れた 3 方向に届く星が何個になるかも出す。
- 過去の目視の判定（A の切り抜き 404 枚: good 70、unclear 84、bad 250）のうち、目録の点から xy 10 µm 以内のもの（深さの記録はない）で、
  good の割合を腕の本数ごとに出す。
- 新しい数え方に進む場合は、既知の星の偶数番で決め、奇数番で値を出す。

## 2026-12-24 14:47 JST — 原因: 手前で止まる線も多いが、主因は枝が線になっていないこと

- star_causes.py、既知の星 70 個。1 個を向く線の平均（対照）: そこで終わる 1.89（.24）、10〜50 µm 手前で止まる 2.59（.48）、通り抜ける .59（.28）。
  向く線が 1 本もない星は 14 %。
- 20° 以上離れた 3 方向以上がそろう星: 終わる線だけで .10（対照 .000）、30 µm 手前までを足して .17（.004）、通り抜けも足して .20（.004）、
  50 µm 手前まで広げて .27（.007）。数え方を直しても、よくて 2〜3 倍。73 % の星は、どの数え方でも 3 方向に届かない。
  ここでは 70 個を全部使った。数え方は選んでいない。
- 過去の目視の判定のうち、目録の点の近くにあるもの（xy だけの一致）: 腕 3 本以上の 32 個は good 17、unclear 6、bad 9（good .53。判定した 404 個全体では
  .17）。4 本以上は 5 個中 4、5 本以上は 3 個中 3 が good。切り抜きは A の順位で選ばれたものなので、目録全体の純度ではない。

## 2026-12-24 14:51 JST — 計画: 線の方向の数を順位づけに足す検査と、線の端での画像の放射状の検査

(1) `scripts/star_feature.py` → `results/line_stars/feature.txt`。過去の目視の判定 404 枚で、good とそれ以外（unclear、bad）を分ける。
土台は、最も近い A の候補（xy 10 µm 以内）の review_score と暗さ。足すのは、その場所を向く線の方向の数（star_causes の、終わる /
30 µm 手前まで / 通り抜けも）。視野で偶奇に分け、偶数側でロジスティック回帰を合わせて特徴量を 1 つ選び、奇数側で 1 回だけ評価する。
指標は、上位 3 分の 1 に入る good の割合。.10 以上上がり、かつ 90 % 区間（視野のブートストラップ）の下端が 0 を超えれば採用。それ以外は証拠なし。
注意: good の 70 個は、star_causes ですでに全部使っている。
(2) `scripts/image_prongs.py` → `results/image_prongs/`。中心の動かし方は line_prongs と同じ（線に沿って ±10 µm、±2 枚）。光線は 4〜25 µm、
幅 7 px、5° ごと、先端の深さは ±4 枚まで、線から 20° 以内は除く。点数は、光線の光学濃度の平均から両脇を引き、同じ量のその画像での
ばらつきで割ったもの。最もよい光線を取る。対象は同じ 114 頂点、実データの in_tile の線の端（40 視野 × 100 本）、合成の遠い端。
規則: 実データの上位 1 % を超える頂点が .30 以上、かつ .2 % で .15 以上なら GO。1 % で .10 未満なら STOP。間は保留。
合成の画像は信号に有利なので、決め手になるのは否定の結果だけ。

## 2026-12-24 14:55 JST — 訂正の計画: 過去の切り抜きの位置は 5〜10 µm ずれている

- star_feature の 1 回目は 404 枚中 266 枚を落とした。過去の切り抜きの位置は、今の候補に対して 5〜10 µm ばらつく。star_causes はその位置から
  5 µm 以内の線を数えたので、「73 % は 3 方向に届かない」は悲観的すぎる可能性がある。1 回目の奇数側の値（+.07、証拠なし）は記録のまま残すが、
  68 枚だけの値である。
- `star_causes.py --recentre` → `causes_recentred.txt`: 12 µm 以内（2 µm 刻み）、深さ 0、±15 µm の中心のうち、方向の数の最大を取る。
  対照（40 µm ずらした星）も同じように最大を取る。
- 探索（採否は決めない）: 判定 404 枚を視野単位で交差検証。土台は 15 µm 以内の A の review_score と暗さの最大。中心を合わせ直した方向の数を
  足す場合と足さない場合の AUC を、視野のブートストラップで比べる。

## 2026-12-24 14:56 JST — 訂正: 既知の星の多くには線が集まっている。画像の放射状の検査は STOP

- **撤回**: star_causes の「73 % の星は、どの数え方でも 3 方向に届かない」「主因は枝が線になっていないこと」。過去の切り抜きの位置が 5〜10 µm ずれているのに、
  5 µm 以内を向く線だけを数えていた。切り抜きの名前には表示の枚数（深さ）もあり、「深さの記録はない」も誤り。
- 中心を合わせ直すと（12 µm 以内、深さ ±15 µm。対照も同じように最大を取る）、3 方向以上がそろう既知の星は、終わる線だけで .47（.025）、
  30 µm 手前までで .69（.071）、通り抜けも足して .79（.104）。4 方向以上は .19（.000）、.33（.002）、.37（.004）。
  目録 v1 は .17 / .06 しか拾わない。落としているのは線の検出ではなく、星の定義のほう。目録の純度の値は変わらない。
- 過去の判定 328 枚（good 67）、交差検証の AUC: A の点数だけ .623、方向の数を足すと .705〜.766。どの数え方でも 90 % 区間は 0 より上。
  探索の値である（6 通りを試し、既知の星を再び使い、位置は最大を取った）。
- star_feature（事前に決めた検査）: 奇数側で +.07 [−.27, +.36]、証拠なし。記録として残すが、候補との対応づけで 404 枚中 266 枚を落としていたので、
  ほとんど何も言えない。
- image_prongs（v26 型、114 頂点）: 実データの上位 1 % / .2 % を超えるのは .09 / .04 で STOP（.10 未満）。合成の遠い端に対しては .02 / .00。
  描いた光線の対照は 10.3、雑音は 3.9。

## 2026-12-24 14:58 JST — 計画: 星の目録 v2、定義の選び方

- 過去の切り抜きのずれは、ばらつきであって座標の約束の食い違いではない（15 µm 以内の A の候補: 平均 +.28 / −.10 ± .33 µm、標準偏差 7 µm、
  位置による傾きなし）。この切り抜きとの照合の箱は、xy 15 µm、深さ 30 µm とする。
- `scripts/star_rules.py` → `results/star_rules/`。候補に頼らず、in_tile の N = 30 の線の対の最近接点を種にして探す。線は点で、終わる（±10 µm）、
  手前で止まる（20 / 30 / 50 µm まで）、通り抜ける、のどれか。方向は、3D で 20° 以上離れた軸の数（切れた 1 本の飛跡や、通り抜ける線は 1 つと数える）。
  規則は 7 通り: 終わる / ＋通り抜け / ＋20 手前 / ＋30 手前 / 全部 30 / 全部 50 / 制限つき（30 µm 以内で止まる線が 2 方向以上、通り抜けは 1 方向まで）。
  許容は 2 通り（3 / 8 µm と 5 / 15 µm）。偶然は、種の 2 本を残し、ほかを 40 µm ずらして、同じように統合して数える。
- 選び方（ここで固定）: 規則 × 許容 × 方向の数（3、4、5 以上）のうち、偶然 / 実数が .25 以下のものから、既知の星 70 個の割合から対照を引いた値が
  最大のものを選ぶ。.25 以下がなければ v1 を残す。70 個は以後、調整用のデータとし、この割合を性能とは呼ばない。
- 純度は、新しい人の判定で出す。v26 型の頂点は「今の入力と試した方法では、確認できる件数まで絞れない」として閉じる。

## 2026-12-24 15:01 JST — 星の目録 v2: 2,731 個、盲検の下見で 40 個中 29 が星

- 固定した規則で選ばれた定義（star_rules、42 通り）: 点で終わるか 30 µm 手前までで止まる線、許容 5 / 15 µm、5 方向以上。2,731 個、偶然の割合 .21、
  既知の星 .29（対照 .002。調整に使った値。v1 の 4 本以上は、より小さい箱で .06）。
- 過去の判定のうち 15 µm 以内のもの: good 70 個中 24、unclear 84 個中 2、bad 250 個中 2。good は調整に使ったデータで、切り抜きはすべて A が選んだもの。
- 盲検の下見（Claude の判定。保存してから鍵を見た）: 40 個のうち星 29、星かもしれない 9、星でない 2。おとりは 10 個中 0。人の判定ではない。
- A も B' もない点は 391 個（.14。対照 .67）。下見に入ったのは 2 個だけ（星かもしれない 1、星でない 1）なので、新しい点の質はまだ分からない。
  v2 は主に、既存の候補の中から星を少数に絞り込んだもの。
- v26 型の頂点は閉じる。繰り返さないもの: 全域の星探し、候補の周りの向きつきの枝、線の端の枝、線 2 本の対、その順位づけ、画像の放射状の暗さ。
  試していないもの: 画像を直接使う学習、より細かい尺度の入力。

## 2026-12-24 15:03 JST — 計画: 星の目録 v2 の人の判定（回答の前に固定）

- `scripts/label_stars.py` → `results/label_stars/`（key.csv は誰にも見せない）。95 か所 ＋ 再提示 10: v2 で A / B' の候補あり、5 方向 25、同 6 方向以上 20、
  v2 で候補なし 20、次の層（終わる＋20 µm 手前、3 / 8 µm、4 方向以上、v2 に入らない）15、v2 に入らない A の候補 10、無作為な位置 5。練習 4 枚は別。
  過去の判定と Claude の下見から 15 µm 以内の場所は、どの層からも除く。
- 判定は good / unclear / bad。示した深さの、円（15 µm）の中に星（3 本以上の飛跡が 1 点から出る）があるか。
- 主の数字: 母集団に重みを戻した v2 の純度。下限 = good ÷ 全体、上限 = (good + unclear) ÷ 全体。層ごとに Jeffreys、標本抽出で合成。予測は .6〜.8。
  下限の推定が .5 以上なら第 1 層のリストにする。次の層は探索だけ。v2 と「v2 に入らない A の候補」の差を、v2 の条件の効果とみる。
  無作為な位置の good が .1 を超える、または再提示の一致が .8 未満なら、誤差を広げて明記する。効率は、この判定では出ない。
- 回答の前に、鍵、層、再提示がどれかは示さない。線の判定（252 枚）は予定のまま。順番は利用者が決める。

## 2026-12-25 12:31 JST — 計画: 星の目録 v3（採否の基準を計算の前に固定）

- 利用者の指示で作り直す（理由は聞いていない）。狙いは「v2 と同じ偶然の割合で、より多くの星」と仮に置く。v2 と判定セット（回答 0 件）は消さない。
- `scripts/star_v3.py` → `results/star_v3/`。入力は v2 と同じ線（in_tile、N = 30）と種。
  1. 種の近くの、終わる線か 30 µm 手前までで止まる線で頂点を当てはめ直す（重みつき最小二乗、σ は xy 2 µm、深さ 6 µm、2.5 σ 以内を採る）。
  2. 点数 = 種の 2 本以外の、20° 以上離れた各方向について log(信号の密度 ÷ 偶然の密度) の和。信号は 2 次元の正規分布、偶然の密度は
     その場所の周り（30〜100 µm）で数えた、同じ種類（終わる / 10〜20 / 20〜30 µm 手前）の線の本数。3 方向以上。σ などは調整しない。
  3. 10 µm 以内を点数の高い順にまとめる。
- 偶然: 種の 2 本を残し、ほかを 40 µm ずらし、同じ手順（当てはめ、点数、まとめ）に丸ごと通す。4 方位で採否を決め、間の 4 方位は最後の数字用に
  取っておく。v2 も同じ 8 方位で測り直して比べる。点数そのものは確率として信用しない。
- 採用の条件: (1) v2 と同じ個数で、偶然の割合が v2 より .05 以上低い、または (2) v2 と同じ偶然の割合で、個数が 1.3 倍以上。加えて、改善が方位間の
  標準偏差の 2 倍を超える、同じ個数で既知の星が .23 以上、上位 1 % の視野に入る点の割合が v2 より増えない。満たさなければ v2 を残す。
- 当てはめなし、偶然の密度を一定にした版は、効果を分けて見るための参考で、採否には使わない。A の候補の有無による重みは、新しい星を不利にするので今回は使わない。
- 採用したら、判定の標本を v2 と v3 の和集合から引き直す（回答の前に計画を記録する）。

## 2026-12-25 12:43 JST — 星の目録 v3（当てはめ + 局所の偶然）は不採用、v2 を残す

- 全 2,025 視野、620 s。採否用の 4 方位: v2 の偶然の割合 .221（標準偏差 .010）。v3 は v2 と同じ個数で .431、同じ割合で 665 個。残しておいた
  4 方位でも .436 / 643 個（v2 .219）。どちらの条件も満たさない。既知の星も 16/70（v2 は 20/70）。
- 参考の版: 当てはめなし（局所の偶然だけ）は、同じ個数で .191、同じ割合で 4,030 個（標準偏差 286、1.48 倍）。局所の偶然を使わない版は .512 / 456 個。
  頂点の当てはめで悪くなり、局所の偶然で良くなった。当てはめは偶然の線にも寄るため、と考えられる（未確認）。
- 当てはめなしの版は、個数の条件だけなら満たす値だが、「参考で、採否には使わない」と先に決めたので採用しない。調べるなら、計画を新しく固定し、
  この版ではまだ見ていない 4 方位で確かめる。
- 利用者が線の品質の確認を先にしたいとのことで、星の作業はここで止め、線の人の判定（252 枚）を待つ。

## 2026-12-25 12:44 JST — 計画: 線の人の判定を、星にどう使うか（回答の前に固定）

- 2026-12-14 と 12-19 の解析と予測（内部 .8〜.9）は変えない。以下はその後の使い方。回答はまだ 0 件。Fable の案を基に、実データで確かめて直した。
- 星の入力（in_tile、N = 30、1,335,643 本）: 端 100 px 未満は 0、300 px 未満は .015。20 µm 未満が .110、20〜50 µm が .651（うち N = 10 を通らないもの
  .264）、50 µm 以上が .239。**判定セットは 20 µm 以上の線だけなので、20 µm 未満の質はこの判定では分からない。** 端の層の結果は、星の入力を変えない。
- 使う量: P_track =（track + track_overrun）÷（全体 − unclear）、層の母数で重みを戻す。区間は 90 %。
- (i) 全体の関門（内側、N = 10 を通る 90 本）: .75 以上かつ下限 .6 以上なら、線は可として星に進む。.6 以上でこれに届かなければ、(ii) を適用して進む。
  .6 未満なら星は再開せず、線の段を直す。
- (ii) 20〜50 µm で N = 10 を通らない 30 本: .5 未満、または (i) の組より .25 以上低く差の区間が 0 を含まなければ、この長さは N = 10 を通る線だけを使う。
  N = 30 の切りの下の 20 本: 切りは緩めない。(ii) の組から .1 以内のときだけ、緩める案を (iii) で調べる。
  裏づけ（orepro）の低い線は、一律には外さない（タイルの中央は、隣の視野からは端でしか見えず、本物でも低く出る）。
- (iii) どれにも当たらない組と、20 µm 未満の線: 入れた場合と外した場合の星の一覧を比べ、外して偶然の割合が .03 以上下がり、個数の減りが 1 割以内なら外す。
- (iv) おとり（decoy + shift）の「飛跡」の割合が .1 を超えたら補正した値を主とし、.25 を超えたら (ii) の除外はせず判定の方法を見直す。再提示の一致が
  .8 未満なら誤差を広げ、(ii) は差の区間が 0 を含まない場合だけ適用する。
- その後の星: 使う線を決めてから、v2 と、star_v3 の nofit（定義はここで固定: SIGMA などの値は今のまま）を作り直す。新しい偶然の目録（新しい方位を
  4 つ、40 µm と 60 µm）で 1 回だけ評価する。基準は v3 と同じ。通れば v2 との和集合から判定の標本を引く。古い 105 枚は使わない。
- 判定者への表示の説明（左 2 枚で位置、右で深さを送って決める、はみ出しの定義）は、本番の回答の前に伝えた。

## 2026-12-25 12:51 JST — 線の判定ページ: 線の真ん中の深さから表示

- 利用者の要望。`label_lines.py render` が `start_slices.json`（線の深さの中央のスライス）を書き、判定ページが最初にそれを表示する（従来は全スライスの中央）。
  画像、標本、集計の計画は変えない。本番の回答は 0 件のうちに変更した。

## 2026-12-25 13:38 JST — 線の人の判定（252 枚）: 内側の線は合格、P_track .87

- `scripts/label_lines_result.py` → `results/label_lines/result.txt`。集計は 2026-12-14、12-19、12-25 に固定したとおり。区間は 90 %。
- 内側、N = 10: P_track .89 [.77, .94]（unclear を偽にすると .83 [.71, .90]）。おとりの「飛跡」率が合わせて .12（帰無 6/37 = .16、shift 0/12）で .1 を
  超えたので、補正した .87 [.72, .93] を主とする。N = 30 は .88 [.77, .91]、補正 .85 [.73, .90]。予測（.8〜.9）と一致。関門 (i)（.75 以上、下限 .6 以上）を通過。
- 長さ別（N = 10）: 20〜50 µm .84 [.67, .93]、50〜100 µm 1.00 [.90, 1.00]、100 µm 以上 .99 [.88, .99]。弱点は短い線。
- 20〜50 µm で N = 10 を通らない線 .83 [.70, .91]: 外さない。N = 30 の切りの下 .81 [.62, .93]: 差 .1 以内なので、緩める案を (iii) で調べる。
- 裏づけの高い線と低い線の差 .01 [−.12, .14]。低い裏づけは偽の印ではない。
- 端（探索、少数）: 100 px 未満で接線向き .56 [.30, .79]（9 本）、動径向き 1.00（10 本）、100〜300 px 1.00（21 本）。
  「100 px 未満で端に平行な線は大半が偽」という予測は、確かめられなかった（半分ほど）。
- 再提示の一致 17/20。注意: 1 枚の中央値 1.7 秒、はみ出しは 0 件。長さの正しさ（P_clean）については何も言えないとみる。効率も、この判定では出ない。

## 2026-12-25 13:38 JST — 計画: 星に使う線と、nofit 版の確認（計算の前に固定）

- `scripts/star_v4.py` → `results/star_v4/`。第 1 段（使う線）: v2 の規則で、今の線、20 µm 未満を除いた線、今の線に N = 100 までの 20 µm 以上を足した線を
  比べる。偶然は 40 µm、4 方位（新しい乱数）。除くのは、偶然の割合が .03 以上下がり個数の減りが 1 割以内のとき。足すのは、偶然の割合の増えが .03 未満で
  個数が 1 割以上増えるとき。それ以外は今の線のまま。
- 第 2 段: 決めた線で v2 と nofit（star_v3 の定義のまま）を作り、第 1 段と別の新しい偶然 8 組（40 µm と 60 µm、各 4 方位）で 1 回だけ評価する。
  採否は 8 組の平均で、基準は v3 と同じ（同じ個数で .05 以上低い、または同じ割合で 1.3 倍以上。改善が標準偏差の 2 倍超、既知の星 .23 以上、
  上位 1 % の視野の割合が v2 以下）。40 と 60 は別々にも示す。

## 2026-12-25 13:40 JST — 線の判定の補足と、次の星の判定の作り方（star_v4 の結果の前に固定）

- 判定の途中（本番の前後は区別できない）で利用者に答えた基準: 飛跡がレールより長いのは track。向きの違う飛跡は、レールの間に収まる長さが半分未満なら
  not_track、半分以上なら track_overrun。線の深さから大きく離れた飛跡は not_track、2〜3 枚のずれは同じ飛跡。
- 読み方: 20〜50 µm は「約 .8、系統的な幅 ±.1」と書く。判定者は 1 人。端点の正しさは評価していない。補正は長さ別に済み（.87）。
- 次の星の判定（70 枚）: star_v4 が合格なら、両方 24、nofit だけ 18、v2 だけ 8、どちらにもない A の候補 6、偶然の目録の点 8、再提示 6。不合格なら
  v2 40、A の候補 8、偶然の点 8、再提示 6。おとりは無作為な位置（前回の下見で 0/10、簡単すぎた）でなく、偶然の目録の点にする。
- 集計: 一覧の純度を層の重みで戻す。下限 good ÷ 全体、上限 (good + unclear) ÷ 全体。偶然の点の good が .1 を超えたら補正値を主とする。
  採用は下限の推定 .5 以上で、「nofit だけ」が「両方」より .25 以上低くないこと（18 枚なので大きな差しか見えない）。
- 画面: 星の深さから表示し、星の基準（1 点から 3 本以上）と、通り抜ける飛跡の交差の扱い（bad）を手引きの最初に書く。

## 2026-12-25 13:53 JST — star_v4: 使う線は今のまま、nofit 版は基準を通過（人の判定待ち）

- 802 s、`results/star_v4/`。第 1 段: 今の線 2,731 個 / 偶然 .224、20 µm 未満を除くと 2,203 個 / .204、N = 100 まで足すと 2,782 個 / .225。
  除く条件（.03 以上の低下）も足す条件（1 割以上の増加）も満たさないので、使う線は変えない。
- 第 2 段（新しい偶然 8 組）: 同じ個数で .182（標準偏差 .007）対 v2 .212（.016）、同じ割合で 1.47 倍（.15）。40 µm では 1.35 倍、60 µm では 1.58 倍。
  条件 (2) と副条件を満たして合格。条件 (1) の .05 の低下は満たさない（.03）。
- 新しい一覧 `stars.parquet`: 3,997 個（4 方向 2,144、5 方向以上 1,851、3 方向 2）、偶然の割合 .21。既知の星 .314（v2 .286）。
  既知の星で見た改善は小さい（22 個対 20 個）。増えた分が本物の星かは、人の判定で決める。それまで v2 が正式な一覧。

## 2026-12-25 13:55 JST — 星の判定セット（70 枚）ができた

- `scripts/label_stars_v4.py` → `results/label_stars_v4/`（key.csv は見せない）。母数: 両方 1,845、新しい一覧だけ 2,046、v2 だけ 588、どちらにもない A の候補
  412,522、偶然の点 6,248（新しい一覧の切りを通り、どちらの一覧からも 15 µm より離れたもの）。どの層も、過去の判定と下見の場所を除いた数。
- 集計は先に固定したとおり。両方の一覧に入る点は、xy 15 µm 以内で対応をとる（深さは見ない）。古い 105 枚は使わない。

## 2026-12-25 13:56 JST — 計画: 短く重い枝のための画像学習、関門の順番（回答と計算の前に固定）

- 利用者の了承（「OK、Fableと相談しながら進めて」）は、小さな関門試験まで。本格的な学習や合成の増産の前には、改めて聞く。通らない可能性のほうが高い。
- 目的: 長い線は o2 のまま。20 µm 以下の短く重い枝だけを狙う。正例は「重く黒く太い飛跡の画素」とし、長さは後で決める。
- 関門 0（人の目）: `scripts/label_prongs.py` → `results/label_prongs/`。twoview_v26 の A 側だけを使い、以後の学習と評価の事象とは分ける。
  合成の頂点（8〜20 µm の重い枝あり）24、合成の長い飛跡の遠い端 12、実視野の長い線の端 16、実物の星（過去の good）8、再提示 6、計 66。
  位置は ±5 µm ずらす。答えは yes / unclear / no（円の中から短く太い枝が出ているか）。
  判断: 正答率 = （合成の頂点の yes の割合 + 負例 28 か所の no の割合）÷ 2、unclear は不正解。.8 以上なら関門 A へ、.65 未満なら打ち切り、間は Fable と相談。
  実物の星は別に示すだけ。実視野の線の端には本物の枝が混じりうるので、2 種の負例は別々にも示す。
- 関門 A（小さな網、構造と設定は 1 つ）: 学習に使わない事象と背景の視野で、線の端の枝を判定。実視野の線の端と合成の遠い端のどちらに対しても、
  上位 1 % で .30 以上かつ .2 % で .15 以上、さらに学習なしの基準（hit、暗さだけの分類器）より 1 % で .15 以上高いこと。1 % で .10 未満なら打ち切り。
- 関門 B（実物）: 人が認めた実物の短い枝 40 本以上で、上位 1 % の検出率が合成の 6 割以上かつ .2 以上。A と同じ試験の中で行う。
- 漏れの対策: 負例に合成の構造を入れる、合成の濃さを実物に合わせて広く振る、何も埋め込まない画像が元と一致するかを確かめる、事象と背景の視野の両方で
  分ける、端から 530 px 以上だけで評価する、点数の高い負例は目で確かめてから使う。
- 素材: v26 の埋め込みで 20 µm 未満の重い枝は延べ約 1,000 本（evalV 308、nagara 306、twoview の A 側 339、ほか 61）。事象の重複は未確認。

## 2026-12-25 13:56 JST — 関門 0 のセット（66 枚）ができた

- `results/label_prongs/`（key.csv は見せない）。母数: 合成の頂点 41、合成の遠い端 19、実視野の線の端 1,439（標本 2,000 本のうち）、実物の星 43。
  練習 6 枚は答えを名前に示す。星の判定（70 枚）とは別で、順番はどちらでもよい。

## 2026-12-25 13:56 JST — 訂正: 短い重い枝の素材は、重複を除くと約 700 本

- twoview_v26 の A 側 110 事象のうち 101 は、v26_embed_nagara（91）か tune（10）と同じ事象で、背景だけが違う。重複を除いた 20 µm 未満の重い枝は
  約 700 本（evalV 308、nagara 306、evalA 33、tune 28、twoview だけのもの少し）。Fable の目安（1,000 本以上）に届かない。
- evalV（100 事象）は、ほかと事象も背景の視野も重ならない。関門 A の評価は evalV、学習は nagara、tune、evalA とする。twoview は関門 0 に使ったので、
  学習にも評価にも使わない。関門 0 と学習は 101 事象を共有するが、関門 0 は人の目の試験なので、網の評価には影響しない。
- 学習用の枝は約 370 本になる。長い重い飛跡の画素も正例に使う。負けた場合は「情報がない」と「データ不足」を区別できないので、学習量を変えた曲線を添える。
