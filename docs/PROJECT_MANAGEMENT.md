# ALBA プロジェクト管理・実行計画

2026-12-04 / PM監査に基づく初版。管理規則の変更はPRと独立レビューを要する。これは設計承認・製作承認・安全認証ではない。

## 1. 成果と変更禁止事項

目標は共通タスク・物理制約下で、費用、性能、質量、精度、剛性、エネルギー、製造性、保守性に関する比較可能なパレート設計を発見すること。440 mm縦平面2Rを最初の比較profileとし、550 gと3 kg/0.50 s・5 kg/0.65 sは参照であり万能な採否条件ではない。3/4/6 DoFは別profile。安全はハード制約。既存 #1–#9、results/release_gate_status.txt、optimization/POLICY.md、#17/#106の受入条件を優先し、未証明をPASSにしない。製作・運転・購入を許可しない。

## 2. 責任とGitHub運用（PM-07）

| 役割 | 操作 |
|---|---|
| PM/コーダー xmeta | Issue作成・更新・完了、進捗投稿、実装、ブランチ、コミット、PR作成・マージ |
| 独立レビュアー metasquare-jp | 独立コードレビュー、査読・再査読結果投稿のみ |
| 所有者 | 予算・調達・実機試験担当と戦略変更の承認 |
| 研究担当（xmeta作業系） | 文献・メーカー・市場・見積根拠調査、Issue/PRへの証拠記録 |

GitHub操作はGitHub MCP、書き込み前にアカウントを確認。開発者が自己承認しない。各実装PRはIssue、目的、差分、検証コマンド/CI、根拠、未解決事項、影響ゲートを記載。レビュー要求→独立レビュー→指摘修正→変更後HEADの再査読。マージ前に最新HEAD・baseとの整合、必要CIすべて成功、独立レビュアーの最新HEADに対する承認、未解決の実質的指摘なし、受入条件との対応を確認。CI失敗/保留、旧HEAD承認、承認者不一致ではマージしない。状況をGitHubから直接読み、ユーザーの「レビューした」だけを合格証拠にしない。人間の承認が必要な決定だけをエスカレーションする。非同期エージェント実行や自動マージの実装済みという主張ではない。

## 3. Epicと依存関係（PM-02/03/05）

| 作業 | 主Issue | 依存・開始条件 |
|---|---|---|
| 基準計測・投資判断 | #122 → #106 | READY、#107成果を再利用 |
| 限定キャッシュ・差分CI | #123 → #106 | #121の査読/CI確認後、#122と計測連携 |
| Rust/Pareto・数値計算 | #124 → #106 | #122の定量判断後、既存等価共有を利用 |
| 3機構以上の統合設計 | #125 → #17 | READY、#1/#2等の条件と既存候補を使用 |
| BOM・加工費・市場調査 | #126 → #17 | READY、共通品から先行、統合案と相互更新 |
| 不確実性と終了条件 | #127 → #17 | 規則設計READY、完全比較は#125/#126依存 |
| 試験準備・設備・予算 | #128 → #1–#9 | READY、P0、実試験は外部承認と設備に依存 |

親Issue本文のリンクで管理（GitHubネイティブsub-issueやmilestoneの作成ではない）。#1–#9の技術受入は元Issueが正本。子Issueが閉じても親の元の受入条件を自動的にチェックしない。証拠不足はOPEN、外部依存はBLOCKED。停止判断と達成を区別する。

## 4. ロードマップ（PM-01）

| milestone | 成果物・退出条件 | Issue |
|---|---|---|
| M0 管理再編 | Epic/子Issue、責任・依存・KPI、管理PRの独立承認 | #17 #106 #122–#128 |
| M1 必要十分な計算基盤 | 全CI基準・効果・安全性の測定、限定キャッシュGo/No-Go、次の投資判断。未達目標は明示して維持 | #122 #123 #124 |
| M2 比較可能な統合案 | 3異種以上の同一profile設計パッケージ・部品/BOM・3D・物理根拠・未証明表 | #125 #126 #1 #2 |
| M3 不確実性付きfront | 同一目的/条件で厳密front・ロバスト評価・未知/除外と探索停止判断、候補別原価 | #127 #125 #126 |
| M4 代表案と試験準備 | 選定理由、設備/費用/担当/承認・安全試験順序、P0リスク管理 | #128 #1–#4 |
| M5 物理検証・市場比較 | 元Issueの全受入根拠、実測モデル、同一タスク比較、全ゲート通過候補のみ実機front | #1–#9 #17 #126 #127 |

M1, M2, M4準備、M3の規則策定は並行。M1の未達を理由にM2を止めない。M4/M5の実試験は承認・安全要件に従う。期日は設備・予算確定後に設定する。工数の初期計画は統合設計35%、物理・安全25%、計算基盤20%、調達・市場10%、PM/品質10%。実測工数で見直し、PR数を工数と見なさない。1レーンにつき実装中のPRは原則1件、独立した文書/調査は並行可、同じファイル/成果物の競合はPMが調整する。

## 5. 高速化の投資・停止規則（PM-04）

#121の既存査読・CIを処理してから追加高速化実装の最大3 PRまたは7暦日（先着）で意思決定レビュー。初回は #121 のマージ時点（2026-12-04 JST、c9a94b95）から開始、12-11 JSTまでに再評価。先行研究の #121 は追加実装PR数に含めない。工数・runner-minutes上限の数値は所有者未承認のため新規高速化機能の実装開始前に記録し、PR分割で回避しない。超過はPM提案・独立レビュー・所有者の予算承認を必要とする。追加PR数は高速化コード変更を数え、修正コミットは同PR内で数える。予算は暫定の管理上限であり、必要安全修正を止めたり受入目標を下げるものではない。限度に達したら新規機能追加を止め、安全な全実行を維持し、未達と代替案を報告。超過は測定根拠と独立レビュー付きPM判断で明示する。

優先: 既存計測の活用 → 等価計算/単純な工程並列 → 1工程の限定再利用 → 実測で重いRustカーネル。既存ビルドシステムを比較し、独自キャッシュの汎用化や全面改修を目的化しない。#123のGoには完全依存キー/失効/独立照合/安全fallback/全CI比較が必要。固定環境で各3回以上、中央値・ばらつき・runner-minutes・維持負担を記録し、全CI短縮の目安10%以上または明確な探索ボトルネック改善を示す。10%は投資判断の暫定目安で#106の受入目標を代替しない。No-Goでも #106 はOPEN。元の目標（通常差分1分、全CI5分、主要カーネル10倍、10万候補、検証削減0）は不変。

CI構想: fast単体チェック、incremental影響範囲、full全再生成、research個別予算、release完全証拠。現行必須CIは変更しない。変更範囲不明/キャッシュ不適合なら全実行。全CIの定期/手動/ローカル経路、HEAD同値、物理ゲートを維持した別PRのみで導入する。

## 6. 設計・探索終了（PM-03/08）

候補パッケージ必須項目: stable ID・比較profile・モデル版・CAD/実形状・インターフェース・全荷重経路・質量/COM/慣性・全域干渉・公差・BOM/加工/保守・動作速度/精度/熱/剛性/エネルギー・故障時条件・根拠SHA/出典・ゲート別OPEN/PASS/FAIL・未知値。不明はnullまたは出典付き区間。部分モデルと完成機の比較を混同しない。原価追加時は旧frontだけでなく比較可能な母集団を再評価。

各探索batchの前に変数範囲、母集団、タスク、制約、予算、測定/モデル不確実性を記録。batch後に厳密front、支配証人、除外理由、代表候補、目的範囲、改善幅、計算費用を記録。工学的有意差は根拠ある不確実性で定義し、厳密支配のepsilonにはしない。2連続batchで実質改善なし、主要不確実性が物理試験に依存、または事前予算到達で停止レビュー。どれも大域最適性の証明ではない。重要な新証拠・制約・価格・モデル変更で再開可。代表案の数合わせを禁止する。#127で規則を検証して具体化。

## 7. 原価・市場（PM-06）

#126: 共通部品から開始し候補固有BOMと結合。JPY、国内、1/10/100台などの比較条件、税/送料、日付、数量、供給・納期、出典を明示。正式見積と参考価格、未知と0を分離。加工・材料・治具・組立・検査・歩留まり・物流・保守を含め、二重計上禁止。比較製品の負荷/到達/動作/精度/連続運転/安全の差を開示し、比較不能を順位付けしない。メーカー回答は実際に得た証拠がなければ未確認とする。購入や外部送信は承認なしに行わない。

## 8. 統合KPI・更新規則（PM-10）

Issue受入チェックとrelease_gate_status.txtを正本とし、PR本文・CI artifact・モデルSHAを証拠リンクとして追跡。下表は2026-12-04のスナップショット、ライブ集計ではない。PRマージ時に対象Issueへ達成項目/証拠/残課題/ブロッカー/次の一手を更新し、毎週または意思決定時にPMが表を更新する。件数の増加は成果ではない。

| KPI | 初期値 | 目標 / 正本 |
|---|---|---|
| 物理ゲートPASS | 0/14 | 全ゲート根拠 / release_gate_status.txt、#1–#9 |
| 比較可能な完成機解析front | 未確立 | 3異種以上の統合候補 / #125 |
| 完成機原価性能front | なし（README記載） | #126 #127 |
| ロバストfront | 未確立 | #127 |
| 全CI wall・runner-minutes | 最新の統制測定未確認 | #122 #123 |
| 差分CI実運用 | 未導入 | #123 / 1分目標 |
| 全CI | 30分timeout（実測値ではない） | 5分目標 / #106 |
| 主要数値カーネル・規模 | 10倍/10万候補未証明 | #124 |
| 証拠削減 | 禁止 | 0削減 / #106 |
| 人間の進行中継 | 発生（回数未測定） | 直接GitHub確認 / 各PR |
| 投資判断 | #121 OPEN、#120まで統合はPR記述 | #122 #123の判断ログ |

進捗テンプレート: 日付/HEAD、Issue/PR、状態(READY/IN_PROGRESS/REVIEW/CI/BLOCKED/DONE)、担当、受入項目と証拠URL、残リスク、次の作業、必要な所有者判断、工数/runner-minutes。DONEは独立承認と受入証拠を要する。既存チェックは保持。追加Issueは既存Issueの責任範囲を検索してから作成。

## 9. 初動（PM-05/09）

- #125: 既存遠隔ベルト・ケーブル・直接駆動・歯車の比較成果（#90–#105）を起点とする。候補ID/同一タスク/不足する全体CAD・BOM・質量・故障条件の台帳を作る。現時点では採用候補未確定。
- #126: optimization/COST_EVIDENCE.md、bom/bom.csv、#94の調達成果を起点とする。共通部品・加工見積の不足一覧から始める。
- #128: docs/PHYSICAL_VALIDATION_PLAN.md の初期試験準備表を使い、各元Issueで前提・実部品・メーカー根拠を確認。費用・担当・設備は未確定。物理試験実行は未承認。
- #122/#123: #121の状態を確認し、既存計測・試行を再利用。全CI効果が測れないまま新規基盤機能を拡張しない。

PM-01〜10の反映先は本書、試験準備表、#122–#128。Issue登録・計画着手と技術的達成を区別する。

## 10. 2026-12-04 意思決定時の追跡（JST）

| KPI / レーン | 状態・証拠 | 次の退出判断 |
|---|---|---|
| M0 | #129 正式承認待ち、旧HEADの2 CI成功 | 現HEADの独立承認・全CI |
| M1 | #121 c9a94b95 にマージ、全3 CI成功。#122 のログ観測 Packaging 923.271 s / 3ジョブログspan計984.384 s（課金時間ではない） | #122 固定環境各3回以上、2026-12-11 投資レビュー |
| M1 投資 | #123 本番skip/cache No-Go、#124 全面Rust移行保留。追加高速化実装PR 0。#121 shadow工程52.091 s全除去でも約871 s残るという観測上の感度。統制短縮率ではない | 上位ボトルネックの反復測定・依存閉包・同値性・安全fallback・工数上限 |
| M2 | #132 査読P1（同じ肩軸受roleの正常明細）修正、再査読と実データCI待ち。4機構、792候補は母集団、価格312件は部分証拠 | 実候補の生成・3異種以上の設計一式、正式部品図面・BOM・全域CAD |
| M3 | #130 査読P1/P2を修正、実行可能性を結合した区間・scenario・coverageの実装、再査読待ち | 実候補の保証区間・実行可能性証拠・停止判断 |
| M4 | #131 P0準備、全14ゲートOPEN。#125の候補別組立CAD/試験義務と接続 | 適格担当・設備/校正・費用/予算・独立承認 |
| M5 | 0/14物理PASS、完成機原価性能frontなし | 実物・試験/測定と市場の同一タスク比較 |

記録担当 xmeta、独立確認 metasquare-jp。基準観測: [#121 Packaging](https://github.com/xmeta/ALBA/actions/runs/47162295325/job/144452821476)、[Numerical](https://github.com/xmeta/ALBA/actions/runs/47162295311)、[changed revision](https://github.com/xmeta/ALBA/actions/runs/47162295034)、[#122](https://github.com/xmeta/ALBA/issues/122)。未測定のCPU/RSS/実工数/課金runner-minutesはnull、次回判断は12-11または追加高速化3 PRの早い方。現在の追加実装数は0。各PRのCIと独立承認を最新HEADで確認する。技術受入チェックは元Issueが正本、実機・製作承認なし。

## 11. 2026-12-04 統合設計・計測の更新（JST）

| KPI / レーン | 到達点と証拠 | 未達・退出条件 |
|---|---|---|
| M0 | #129 HEAD 5261724e、#131 HEAD ceb34485 のNumerical/Packaging両成功確認（各 47171531480/47171531514、47171538258/47171538203） | 最新HEAD正式独立承認。管理文書更新後のCI再確認 |
| M1 | #121/#129/#131のPackagingログspan 923.271/913.050/901.320 s（異なるHEAD、統制反復でない）。中央値913.050 s。上位3工程中央値118.380/83.330/51.924 s。#122の追記証拠参照 | 300 s未達、追加高速化実装PR 0。#123本番cache/skip、#124全面RustはNo-Go。3 PR/7暦日、12-11再評価、工数・runner-minutes上限未承認 |
| M2 | #132 実データ4候補、肩支持stockと4軸受、伸展/折畳SCAD+OBJ、計325部品モデル・16ファイル、99姿勢/候補、13,085部品対の包絡診断。1/10/100台共通購入品の切出し・包装数量・固定掲載単価算術、歯車は共通項目限定 | 製造図面・公差、取付、未価格部品、加工/組立/検査の見積、実物質量・性能。包絡重なりを実干渉の確定値にしない |
| M3 | #132 既存792候補を共通12仮定シナリオで再順位付け、全条件共通の計算上front 4件（ケーブル）。4種CAD候補の有限仮定内区間支配。#130を先に承認・マージ | 実機比較792件unknown、保証front 0。根拠ある実性能・原価区間と制約証拠、探索停止の独立判断 |
| M4 | #131試験準備、#132候補別ゲート設備・危険・校正・予算・未送信照会台帳 | 詳細治具、仕様・担当、調達/安全承認、費用、実測 |
| M5 | 0/14ゲートPASS、製造可能完成機CAD/完全BOM/完成原価front未達 | 実証可能性と比較条件を満たす証拠 |

設計担当xmeta。詳細な候補ID・実レポートdigest・試験結果は [#132実データ検証報告](https://github.com/xmeta/ALBA/pull/132#issuecomment-7388425348)。各Issue #122–#128に進捗を追記、独立承認前に受入チェックを完了扱いしない。実装レーン#132を維持し、重複PRを作らない。物理試験・発注・外部照会の送信未承認。

## 12. 2026-12-04 統合研究の提出と基点整合（JST）

| レーン | 到達点 | 未達・次の判断 |
|---|---|---|
| M0 | #129/#130/#131 は独立承認と必須CI後にマージ済み。main 基点 7d1bb0f4e9199bf58e14338f5729f8dd71dd1f27 | 管理KPIは実証と区別 |
| M1 | #122 Packaging基準中央値913.050 s（異なるHEADの観測）。#132 最終統合生成71.694 s、CAD50/50・Pareto12/12・DAG7/7（実装HEAD 8309f333a95d16b02c3733976b8e19c5468bb5aa） | 全CI固定cold/warm各3回未実施、300 s未達。#123 cache/skip No-Go、#124 全面Rust保留、投資期限12-11、追加高速化実装PR 0 |
| M2 | #132 25ケーブル配索診断（16モデル干渉、5寸法不成立、4 UNKNOWN）、支持歯車4案、ILM1案。既知仮包絡重複17部品対解消。詳細35設計41シナリオ、CAD11設計 | 配索・保持・実歯形・公差・取付、ILM別stockの動力学再統合、残24個別CAD、実物検証 |
| M3 | 792既存+30新規=822設計、827有限機械観測、計算上非劣2・確実支配820。ILM15%不成立除外 | 全822実機unknown、保証front 0。全原価・精度・剛性・安全証拠不足。探索終了を宣言しない |
| M4 | 35設計の独立保持・計測・組立・ロットRFQ台帳 | 実保持部品、実強度、治具・設備・校正・予算・所有者承認不足。14ゲート全OPEN |
| M5 | 完成機CAD・完全BOM・完成原価・保証front 0 | 物理検証・市場同条件比較未達 |

実装HEADの生成JSON SHA256: `f80e5f0e1fce965aac855bee53f2d40c0a6649ccdb3f63c5c3bb4a15bdc7b4ef`（15,901,280 bytes）。[PR #132 の検証記録](https://github.com/xmeta/ALBA/pull/132#issuecomment-7391120199)。この証拠は実装HEADのローカル回帰であり、main同期後HEADの必須CI・独立承認を代替しない。受入条件の変更なし、全Issue OPEN、購入・実機運動・外部RFQ送信なし。

## 13. 2026-12-04 配索・取付・保持研究とCI修復（JST）

| レーン | 到達点・根拠 | 未達・次の判断 |
|---|---|---|
| M0 | #129–#131 マージ済みの記録を維持。#132 継続 | 最新HEADの独立査読と必須CIのみでマージ判断 |
| M1 | #132 旧HEAD 56e14549 Packaging 47195323510 step147 import失敗（Numerical成功）、[独立変更要求](https://github.com/xmeta/ALBA/pull/132#pullrequestreview-6178136061)。module-local import修正、個別実行成功。今回最終ローカル統合生成126.093 s、旧CI工程55.988 s wall/53.61 s user/2.61 s sys/1428648 KiB RSSは別HEAD/環境、旧失敗runは全CI達成証拠でない | 913.050 s基準、300 s目標未達、固定cold/warm各3回・全CI統制比較未実施。新規高速化実装PR 0、12-11投資再評価、cache/skip No-Go、Rust全面移行保留 |
| M2 | 配索6軸方向案、-30/+60 mmの9姿勢中心線侵入0（UNKNOWN124/108）。ILM取付20 g/シナリオを370.179 g stockで置換、3.132 kg、20/25%のみ24/192再計算。歯車4反力支持stock、4組合せ保持CAD、4代表独立保持stock。172 CADファイルmanifest | 実経路・取付・端末/疲労・公差・歯形・支持強度、ストラット名目曲げ約379 MPa、実ロック、ILM固定/熱、全域・実精度未達 |
| M3 | 基準822 ID/827有限観測維持。追加19研究ID、合計841 ID/837有限観測、有限機械支配825/未判定16/非劣証明0。実機全841 unknown | 実原価/剛性/精度/容量/安全区間なし。停止判断未達、未知設計は排除しない |
| M4 | 4方式と支持4配置組合せの独立保持stock・荷重・治具・計測・RFQを追跡。ILM 5kg静的肩/肘29.330/10.238 Nm | 実機保持/防護・取付強度・校正・設備/担当/予算・所有者承認不足、14物理ゲートOPEN |
| M5 | 完成機CAD/BOM/原価/実機保証front 0 | 同条件の物理・市場比較、正式見積未達 |

実装コミット `0b5ac9792bf3a33d4336c2813ed926aa93acae7a`。最終ローカル生成 SHA256 `19a9c361c16e5f4fa9c0380cabf20e3b0f3019d3ccf273a9be86bd855dbd9089`（21,173,284 bytes）、172 CAD files / 74,718,976 bytes、個別CLI CAD回帰60/60、robust Pareto12/12、Report DAG7/7、合計79/79、exit0。実データ再生成一致、全ファイルmanifest、公開所有権・rollback負例を検証。独立事前確認でも同一report・全172 CAD digestと追加9回帰を照合済み（正式承認の代用ではない）。二パス同時クラッシュ原子性・並行出版は未保証、CAD DAG always-run維持。既存受入条件変更なし、#122–128 OPEN、購入・RFQ送信・実機運動未承認。

## 14. 2026-12-04 #132マージと後続荷重経路研究（JST）

| レーン | 到達点・証拠 | 未達・退出条件 |
|---|---|---|
| M0 | #132 HEAD 2b3ded74、metasquare-jp [独立承認](https://github.com/xmeta/ALBA/pull/132#pullrequestreview-6178437475)、Numerical 47201550615 / Packaging 47201550788 全成功、main 整合後 xmeta がマージ 970c0ad43b498129782b76463fc046343d0d0d19。#129–131 マージ記録維持。後続 [#133](https://github.com/xmeta/ALBA/pull/133) | #133 最新HEAD独立承認・必須CI成功・main整合前はマージしない |
| M1 | #132 成功Packaging job144594280761のログspan 1132.640 s、assembly生成74.578 s / user71.59 / sys3.21 / peak1460176 KiB、再生成回帰74.446 s。基準913.050 sは異HEAD中央値。#133 ローカル生成179.251 s（追加12研究、別環境） | 全CI300 s未達、固定cold/warm各3回・queue/runner-minutes未完、12-11投資再評価、追加高速化PR0、cache/skip No-Go、Rust全面移行保留 |
| M2 | 4方式後続12 ID、260 CAD manifest。−30mm cable中空端末4案中心線36/144→0/72（部品数変更）、belt保持ポスト33→18/0、spur支持/保持4案変更・追加部品重複評価180/162→39/48、名目曲げ379→101 MPa、ILM65/70mm flange/出力bridge 3.237/3.271 kg | 同一部品対の意図接触分類/母集団差を精査、実端末/調整/巻掛け一体CAD・支持、公差、歯車保持/カラー・前腕干渉、ILM締結/接触熱/剛性。名目stockは完成形状ではない |
| M3 | 841既存ID+12=853、837+4=841有限観測、条件付き機械支配827/未判定26/非劣証明0、全853実機unknown。belt/spur stock-only感度を別保存 | 完成機原価/性能/安全区間と物理証拠不足。未判定候補を除外しない、探索終了なし |
| M4 | 12派生設計の親BOM出典・部品ID・組立・荷重・未送信1/10/100 RFQ、14試験要求・治具・故障経路。独立保持stockを具体化 | 実ロック、端末・支持・締結強度、独立 containment、熱・精度、設備/校正/担当/予算/所有者承認。14ゲートOPEN |
| M5 | 完成機CAD/BOM/原価/保証front 0。33,247円は共通5購入品部分参考 | 正式見積と実証可能な同一条件比較 |

#133 実装 `b421b0a45ca1ad9c73fda0fe832646b4b3bd1d7f`。ローカル最終生成179.250731 s、SHA256 `f1930e562d9eb3491a9778a019c7132a6dedbec63748195457c84852851a8eaf`、25,330,169 bytes、CAD260 files/123,587,490 bytes。単独CLI CAD67/67、Pareto12/12、DAG7/7、合計86/86 exit0。実データ再生成一致・manifest照合・異常入力検査。検証環境とリモート9コード/workflow blobs一致。独立事前確認260/260 digest・追加7/7（全86独立再実行ではない）。P2: spurの旧pair dedupで意図界面分類差があり、before/after追加部品数も異なる。ソケットCADはpose-specificの直線span previewと別巻掛け診断、adjuster/支持は未知。ILM ideal-series annuliはパッド/締結を含む実組立剛性ではない。次回改善課題として保持。既存Issue受入要件変更なし、#122–128 OPEN、購入・RFQ送信・実機運動未承認。


## 15. 2026-12-04 独立保持・荷重経路・端末機構研究（JST）

| レーン | 到達点・証拠 | 未達・退出条件 |
|---|---|---|
| M0 | #133 HEAD a890cbdf11e253e6138f2c9cb8953f68ee76eea0、[metasquare-jp 正式APPROVED](https://github.com/xmeta/ALBA/pull/133#pullrequestreview-6178960339)、Numerical 47207486521 / Packaging 47207486387 成功。main整合後 xmeta がマージ 0645da824c0ed7bf293f21e5e97dfebdd3d73c2d、main同一確認 | 後続PRの最新HEAD独立承認と全必須CI前はマージ禁止 |
| M1 | #133 Packaging job144615648682ログspan1488.676s。基準913.050s、#132 1132.640sは異HEAD、統制比較でない。後続ローカル生成235.694s | 全CI300s未達、固定cold/warm各3回・課金runner-minutes未取得。12-11投資再評価、追加高速化PR0、skip/cache No-Go、全面Rust保留 |
| M2 | 12派生ID（cable1/belt1/spur8/ILM2）、336 CAD。端末4/巻掛け2/尾部4同時CAD9姿勢、同一自由経路socket診断36分離/36UNKNOWN。belt25姿勢同一未分類0→0、spur25姿勢OD32 87→30/OD36 112→30、追加未分類0・意図変更8対、ILM31姿勢追加未分類186/案 | 実把持・調整・疲労・保持・公差/連続領域未達。spur折畳残留、ILM追加干渉を解消。CAD stockは実部品保証でない |
| M3 | 853+12=865 ID、有限観測841維持、有限確実支配827/未判定38/非劣証明0、実機全865 unknown。機械stock-only前後値・支配再判定十分条件を保存 | 保証原価/性能区間、実機実行可能性、全域安全証拠不足。探索終了しない |
| M4 | belt両面摩擦・ばね/解除包絡、spur独立保持・反力梁、ILM締結座/保持リング。親BOM/RFQ未送信、14試験要求/治具/故障経路。別資料 bom/retention_brake_catalogue_leads.json で実カタログ3品種と参考掲載価格1/10/100算術を追跡（モデル非入力） | 実保持定格/取付/制動寿命/動作時間/担当/予算/設備/校正未確認。全14ゲートOPEN |
| M5 | 完成製造CAD/BOM/実原価/保証front 0、公開価格は部品参考のみ | 見積、物理証拠と同条件市場比較 |

実装コミット `155144521b20ebfca54f68eba251233578f9f083`。最終ローカル生成235.6941954s exit0、SHA256 `c2aeda37b5e93e83301040cb7e1f4fa1b570a246887d31a947bed416b06e6515`、40,437,930 bytes、336 CAD/172,896,021 bytes、検証snapshotの10コード/workflow blobs一致。旧版の再生成テストは意図界面分類根拠修正で中止し最終版に切替。全回帰の最終結果は後続PRの証拠コメントで記録。実機適格性・正式価格はnull、実機運動/購入/RFQ送信未承認。既存Issue受入条件・チェックを維持。#122–128 OPEN。

## 16. 2026-12-04 保持荷重経路・軸方向包絡・端末詳細の正規統合（JST）

| レーン | 到達点・証拠 | 未達・退出条件 |
|---|---|---|
| M0 | #134 HEAD 7098f5911a90f9bd76219229e95104608b8a3bbc、[独立再承認](https://github.com/xmeta/ALBA/pull/134#pullrequestreview-6179818693)、Numerical 47218785615 / Packaging 47218785758 成功。xmeta がマージ 587c07d276665a6fbe48ad5c64be9bd98475cbbf、main同一確認 | 後続PRは最新HEAD独立承認と全必須CI前にマージ禁止 |
| M1 | #134 Packaging job144655195402ログspan1065.231 s。基準913.050 s・#132 1132.640 s・#133 1488.676 sは異HEAD、統制比較でない。後続ローカル正規生成316.684 s | 全CI300 s未達、cold/warm固定各3回・課金runner-minutes未取得。12-11再評価、追加高速化PR0、#123本番skip/cache No-Go、#124全面Rust保留 |
| M2 | 旧865設計を維持、spur9/ILM2/belt1追加、cable3診断のみ。450 CAD manifest全件照合（旧336不変）。spur31共通姿勢未分類45→0、追加未分類0、固体梁/中空上梁/外側24x6下梁を比較。下梁名目177.749→44.437MPa、たわみ5.643→0.705mm (E70GPa)、偏心ねじり0.768Nm。ILM25共通姿勢150→0、belt25共通姿勢0→0/追加未分類0、54ばね感度。cable自由経路36分離/36UNKNOWN維持（±8mm）、端末UNKNOWN108→111/108、市販包絡108→171 | 意図接触・UNKNOWN、未評価連続域、締結/実歯形/疲労、ケーブル調整・支持・端末適合、ばね/解除/摩擦/熱、ILM実取付/接触熱・実剛性。改善したstockモデルは実干渉・実強度の証明ではない |
| M3 | 877設計/841有限観測、有限確実支配827/未判定50/非劣証明0。23新規stock-only比較は有限観測に追加しない。実機全877 UNKNOWN、保証front0 | 完成機性能・原価・実行可能性区間不足、探索終了しない |
| M4 | 15候補/診断記録、1520部品inventory項目/50 scenario参照、親digest・CAD・変更pair coverage・意図接触・荷重/組立・14試験要求、1/10/100 RFQと加工/組立/検査/物流を接続。全ロット実原価null、RFQ未送信 | 14ゲートOPEN。実保持/故障封じ込め、設備/校正/担当/予算・所有者承認不足 |
| M5 | 完成製造CAD/BOM/実原価/保証front 0。33,247円は共通5購入品参考。Kendrion公称保持・非常停止仕事は別診断 | 正式図面/見積、物理証拠、同条件市場比較 |

正規生成（隔離ローカル検証）exit0、316.6841206 s、SHA256 `078016d51371bf90a76c6ab4c82d0c856173b15501618949c3689d62df90b1cd`（62,468,549 bytes）、450 CAD / 257,688,439 bytes、既存336 manifest項目とmechanism_studies完全一致。再現方法・証拠契約は [CLEARANCE_STUDIES.md](../cad/CLEARANCE_STUDIES.md)。全関連回帰の確定結果は後続PRの証拠コメントで記録する。既存受入条件・チェック変更なし、#122–128 OPEN。実機運動/購入/製造/RFQ送信未承認。550gは一律の棄却条件としない。

## 17. 2026-12-04 #135 独立査読P2修正（JST）

#135 初回HEAD `2aeb7683438fbc0b024a2378f511f978397a2ee2` は [metasquare-jp REQUEST_CHANGES](https://github.com/xmeta/ALBA/pull/135#pullrequestreview-6180359870) によりマージ不可。ケーブル±8mmの36 CADヘッダー候補IDと同一端末内部の部品対漏れを修正。各案9姿勢12,258変更部品対評価（8,028共通・4,230追加・削除0）、共通新規正体積重複0、追加正体積36（anchor bridge/reaction plate、全9姿勢×4端末、意図界面未確定）、after UNKNOWN -8=447/+8=444。診断のまま、実機保証なし。新規正規生成294.2494507s exit0、SHA256 `e2c4eba96375dedb89e51722233d4d68fd66c9f655c0894f7e84476e9f542be6`（69,235,877 bytes）、CAD450/257,690,833 bytes全manifest一致、36ヘッダー修正・他414不変、追加114 CAD候補ID一致。関連回帰25/25（support2/2、clearance4/4、DAG7/7、Pareto12/12）。旧104/104は旧HEADの実績。877 ID/841有限観測、827確実支配/50未判定、全877実機UNKNOWN、全14ゲートOPENを維持。#122–128 OPEN、12-11投資期限、cache/skip No-Go・全面Rust保留・全CI300s目標を維持。固定条件性能改善を主張しない。購入、外部RFQ、製造、実機運動なし。最新HEADの必須CIと正式再査読が揃うまでマージ禁止。詳細 [CLEARANCE_STUDIES.md](../cad/CLEARANCE_STUDIES.md)。

## 18. 2026-12-04 接合・保持座研究の正規統合（JST）

- M0: #135 exact HEAD 7a177bf86acd2de7523b9bc233e07fec85abaa35、[独立承認](https://github.com/xmeta/ALBA/pull/135#pullrequestreview-6180429780)、Numerical 47226572692 / Packaging 47226572538 成功。xmeta がマージ 7de489363ca8a9cf1cf0defa342b5c2c86656ddb、main同一確認。
- M1: 今回の個別正規生成371.4410009秒、全体再生成一致試験503.284秒。全CI目標300秒未達、基準913.050秒との統制比較ではない。12-11投資再評価、#123本番cache/skip No-Go、#124全面Rust保留。必須試験2suite追加、既存検証を省略しない。DAG未宣言変更は保守的な全実行。
- M2: 歯車突合せ31姿勢の変更対positive372→0、stock 2.312769→2.296699kg、下梁82.4256gは中空上梁からの増分。ILM R65/70 OD7→9、25姿勢positive0→0、名目たわみ3.635→1.190 / 3.382→1.108mm（E70GPa）、20/25%のみ。belt25姿勢positive75→0、1.022676→1.002381kg、54ばね感度。cable ±8mm union partition各36→0（外形和集合保持、UNKNOWN366/案）、+8mm角穴座は旧対4374除去/18360追加・new positive0/UNKNOWN714、未適格診断。除去を分離扱いしない。3診断とも自由経路侵入0/72。
- M3: 877→881独立設計、841有限観測維持、827確実支配/54未判定、保証付き非劣解0、全881実機UNKNOWN。7 stock-only scenarios、ケーブル3診断は設計数に含めない。
- M4: 7契約/530 component records/34 scenario refs。ケーブル一体加工ブランクは公称4/40/400個（1/10/100台）、実数量・正式見積null、RFQ未送信。接合、支圧、実材質、公差、ばね・解除・熱、端末疲労/EA、独立保持容量、設備/校正/担当/予算は未確定。全14ゲートOPEN。
- M5: 完成製造CAD・完全BOM・完成原価・保証frontは未達。33,247円は共通5購入品参考。購入・外部RFQ・製造・運動なし。

正規生成exit0、93,524,072 bytes、SHA256 `f03a04890687d8b5b86818f19d8ad2b6b2be118ca6d1ae5042370bb7998c2021`、528 CAD / 325,689,407 bytes、旧450 manifest不変、旧report各section（manifest除く）一致。新78 CAD生成時メッシュ検証・全528 manifest実ファイル照合。対象37/37、全体再生成一致4/4（503.284秒）、計41/41。事前独立査読は正式PR承認ではない。[JOINT_STUDIES.md](../cad/JOINT_STUDIES.md) に完全ID・再現・制約。#122–128 OPEN、既存受入チェック維持、550gを一律棄却条件としない。次は実締結/部品仕様/荷重分配/動的保持/試験準備を優先し、数合わせをしない。

## 19. 2026-12-04 #136 main 統合CIの時間予算障害と修復（JST）

- #136: 正式独立承認・PR Numerical/Packaging success後、xmetaが実マージ `21f0f789c2891ead4f10fbd60d9e001d8960e381`。main push Numerical [47268017109](https://github.com/xmeta/ALBA/actions/runs/47268017109) success、37/37。Packaging [47268017070](https://github.com/xmeta/ALBA/actions/runs/47268017070/job/144823382372) cancelled、step176、後続試験/成果物未実行。実ログ開始04:38:14.5463159 UTC、割込み05:08:14.1880242（1799.642s）、全span1805.094s。設定30minと一致し時間予算枯渇を強く支持、明示timeout理由コードは未取得。旧PR初回cancel原因不明を維持。main CI全成功とは扱わない。
- 修復: timeout延長せず、連続prepare（旧136 run blocks）→screen（旧55 run blocks）へ分割。全191旧run blocks保持、2回帰suite追加。prepare成功をscreen最初の条件とする。各30分、同一checkout SHA/run/attempt、初期入力・非出力source不変、許可済出力のみ更新、archive SHA・個別path/size/SHA・plan digest・producer/consumer実コンテキスト照合。既存trigger/concurrency維持。異attempt再利用禁止、必要時はfresh全run（無目的な再実行禁止）。
- DAGの同一job厳格結合を維持、明示prepare→screenだけ別契約。元計画UTC日を日付依存2工程へ渡す。Python patch version/依存版/OS arch/thread設定を照合、runner環境・profile記録は段階別保持。全193 profiled commandsの順序・exit0・run/attempt/job、CAD manifest・DAG inventory実ファイルSHA、既存packaging-screen artifact pathsを最終検査。fresh同一run内転送であり本番cache/skipではない。
- ローカル実データ11入力197,176,062 bytes→archive16,776,902 bytes、復元後の全SHA/固定入力/実load_sources系譜一致（synthetic runner identity、実CIではない）。receipt SHA256 `65bacd11978774c50cf01a5fc33608a1fb75aca03cb9d7ffb2d402840b2df471`。関連ローカル回帰23件（DAG8、handoff10、split4、環境1）成功。旧メカニクスreport/CAD変更なし。GitHub環境・転送時間・全CI/runner-minutes改善未証明。
- 300秒目標未達、12-11 JST投資判断、#123 cache/skip No-Go・#124全面Rust保留、#122–128未達受入維持。881研究設計/841有限観測/827確実支配/54未判定、実機881 UNKNOWN・保証front0・14 OPEN。購入/外部RFQ送信/製造/運動なし。新HEAD独立APPROVED/必須CI成功/behind0/mergeable/非blocking/identity確認までマージ禁止。修正後main pushは別証拠で確認。

### 19.1 #137 初回実CIの別runner間厳密比較障害と再修復

- 旧HEAD `c14fe997ffa3abd36608da59b635e1da06185053`、[Packaging 47274001557](https://github.com/xmeta/ALBA/actions/runs/47274001557) attempt 1。prepare 147/147 success（886秒、実ログ884.726秒）。Artifact 15813576245（142,602,767 bytes、SHA256 `5cda3848eb2592905a47c202074e9fc42b1f8f50867568a9eef7835612bb5276`）、79新規CAD/report/trace、全115ファイル、138 profiled commandを原本照合。screenで復元・環境検査・CAD再生成一致・旧cancel工程通過後、[step61](https://github.com/xmeta/ALBA/actions/runs/47274001557/job/144849214474) `common_envelope_shadow.py` が13.354秒で `ValueError: independent common envelope differs`。screen実ログ641.160秒、後続DAG/coverage/upload未実行、最終artifactなし。旧HEADマージ禁止。
- 参照生成と独立厳密byte比較を別runnerへ分離したことが障害の構造。CPU/SIMD/libm等の差は仮説であり実差分・根本数値原因は未確定。数値計算・厳密比較を変更せず、参照生成済みprepare末尾にcommon-envelope test、shadow test、shadow CLIの3連続ブロックのみ移動。旧139/52、実141/52、全193保持。逆正規化した旧191コマンドdigest `5bd6bf9439cf82a9b9cf6c139291035e4fccfb753d445add7b370d3cec24edcc`、新実順序digest `88ff78611bd0909a0e34d505c200bbaa68181581533813b1c3a98db97103229e`。30分/job、同一run/attempt、全検査、最終artifact契約維持。
- 許可出力にshadow reportのみ追加。screen最終検査ではproducerのmanifest SHA pin、fresh shadowのsize/SHA、checkout、3独立再生成・厳密byte一致、No-Go/OPEN、参照report/manifestの引継ぎSHAと最終実SHAを拘束。Windows回帰31件中30成功・Linux native固有1 skip、独立YAML解析一致。別隔離rootで実入力を用いた未変更CLIの参照再生成（40,649,771 bytes、SHA256 `81d47c2991da2ca3e619c3ccb475939b4af5a15d216d0c5eeb2a2a80679e2e0a`、manifest `790dd842cc89f5849d81262413542819ca762852bd880d5346a792427f34601b`）は既存原本と一致。3 fresh trials 30.081/30.540/28.304秒、全byte一致、shadow SHA256 `1176f0feffc31e7b6e502a4417a4c83556de6ea31831c01f5772a4ad056478da`。Windows native inventory非対応でshadow reuse非適格、本番cache/skip権限なし。Linux実CI成功の代用ではない。
- 最新HEADの正式再査読・全PR CI・最終artifact・条件付きマージ・main push CIは別途実証が必要。旧HEAD承認・Numerical成功を流用しない。300秒目標、12/11投資判断、#123 No-Go/#124保留、14 OPEN、実機881 UNKNOWN、購入/RFQ/製造/運動禁止を維持。
- 局所実3成果物を新handoffでpack/restoreし、全SHA・DAG binding一致（archive `ba526b01ad0ddc422bac47c9edc7e0cd18820358f4923ff0827215c58d722b1b`、manifest `d967a7fed322a31e2ad18291210e2d85805cd9dbb36d62a5b9f9fd493ee0be61`）。実ローカルshadowのevent SHA欠測は最終拘束が拒否し、別の合成event SHAのみのcopyで最終pin拘束成功（archive `bb43660ad1cc212d794a9ac51af2ab8f2a658e4e9e2dcec89755cb78a32b1f0f`、manifest `e4d93691d86d9db8e87dfa2d29b7794beb2233c3bb4aef7d8ae99cd68728d5bd`）。合成runner identityでありhosted CI証明ではない。
