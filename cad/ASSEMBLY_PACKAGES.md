# 候補別3D組立・原価・安全性評価（#125/#126/#127/#128）

## 再現手順

Packaging screen で先行する既存生成・検証を完了した後、以下を実行する。

```sh
python cad/integrated_design_intake.py --report results/cad_integrated_design_intake.json
python cad/test_integrated_design_intake.py
python optimization/test_robust_pareto.py
python cad/test_assembly_geometry.py
python cad/test_assembly_assessment.py
python cad/assembly_packages.py --report results/cad_assembly_packages.json --cad-dir results/cad_assembly_packages
python cad/test_assembly_packages.py
python cad/test_assembly_clearance.py
python cad/test_assembly_readiness.py
```

出力は4機構それぞれの伸展 `assembly.scad` と `assembly.obj`、折畳 `folded/assembly.scad` と `folded/assembly.obj`、候補ID・元レポートdigest・CADファイルSHA-256・部品ごとの寸法/出典/未確定項目、BOM・荷重・評価を含む `cad_assembly_packages.json`。OBJはmm単位の部品別閉メッシュであり、OpenSCADは同一形状のパラメトリック出力。個別の形状は閉曲面・向き・正の体積・寸法を検査する。全体をBoolean unionした一体部品や完成製作用STEPとは異なる。元データの寸法が利用可能な場合はIDとdigestで照合し使用する。残るベース、モータ取付、穴、公差、ガード等は仮包絡。部品間の重なり/組立可能性/全域干渉を合格判定しない。

## 選定と評価

792件を保持し、各機構内の厳密frontで移動部質量最小となる全同値IDを保存、そのうち辞書順最初のIDを初回CAD作業用に選ぶ。これは再現性のための暫定選定で、最小原価・全機性能最良を意味しない。550gで除外しない。異なる軸の最小値は合成しない。実機の保証区間や制約適合が欠測なので、#127実装に全792件の未知区間・unknown実行可能性を入力し、確実支配/保証frontを得られないことを記録する。解析・実測が揃った時点で全母集団を再比較する。

候補ごとに源モデルの質量/COM/慣性、絶対・相対座標の伸展水平静的全重力トルク、荷重経路、実機未知量、機構固有の故障モードを記録。駆動機構ごとの既存モデルに限定して、ベルトの電流/銅損/バス電力、ケーブルのEA/張力/剛性、直接駆動の出力要求、歯車のメッシュ・公称剛性を転記し、異なる物理仮定を跨いだ順位付けは行わない。既存TCP complianceモデルの70/140 GPa、1/5/10 kNm/rad、独立/理想結合2管の12シナリオを候補形状に適用する。測定値、保証境界、動的TCP誤差、温度上昇を意味しない。

BOMはCAD部品IDと未モデル化の機能を網羅する準備台帳。部品数量・実装価格が確定していない行はnull。5行の部分購入価格を元ID・包装数量・対象部品へ結び付け、重複集計しない。1/10/100台の正式見積、加工、治具、組立、検査、物流、保守の未確定項目を分離する。既存価格観測の代替候補は元調達レポートに残る。市場参考: `assembly_market_observations.json`（国内公開掲載、2026-12-04参照）。自由度、最大負荷、動作経路、繰返し精度/動的誤差、安全条件が異なり直接比較不能。実際の見積や発注は行っていない。

物理試験14件は候補別にOPEN。#1–#9の正本と #128の手順、設備、承認を優先する。今後、実部品図面、完全CAD、公差・全域干渉、実物の質量/慣性、正式BOM、荷重・疲労・熱・精度・安全の独立証拠を取得する。設計成果を製作・運転承認へ昇格しない。

## 製造準備の追加検証

* 支持構造レポートの固定STOCKを再利用し、J1の61903-2RS1（17×30×7 mm）2個、J2の61908-2RS1（40×62×12 mm）2個、軸・スリーブの源モデル形状をIDで結合する。肘のRE2008/RE2508は候補固有の径・幅と質量ledgerを照合する。寸法はカタログ外形であって公差・予圧・適合保証ではない。
* `pose_assembly` の肩角・相対肘角に従って各部品の仮の取付群を移動。q1は暫定±120°、q2はnominal.tomlの±150°、30°刻み99姿勢。全ての部品対を保守的外接包絡で検査する。重なり可能、接触可能、包絡分離を区別し、最小代理値と姿勢を残す。歯面/軸受内部/可撓伝達/公差/掃引の間の連続安全性は未確定。実干渉なしとは判定しない。
* `manufacturing_readiness` は元質量ledger全行と価格根拠を突合。従来未対応の歯車候補には、共通部品のledger行が一致する既存ベルト候補からのみ5購入行を参照する。原価全体の価格転用ではない。136/140 mmの管材に既存の3 mm切断余裕を仮定し、1/10/100台分の整数の切出し・包装数量・公開単価固定の参考額を計算する。正式見積、加工時間、歩留まり、組立、物流、治具費はnull。調達可否は未確認。
* `assumption_comparison` は同一の12剛性条件について全792候補を再順位付けし、全証人のdigestと非劣解IDを残す。4 CAD候補に対して有限の仮定シナリオ内の区間支配も計算する。ここでのfeasibleは計算モデルの評価可能性で、実行可能な実機や安全性ではない。完成機の `robust_comparison` は全792件unknownを維持する。
* 候補ごとの試験準備、設備、校正、危険・防護、根拠Issue、予算、未送信の照会を保存。実物試験の合否はすべてOPEN。
* 22箇所/候補の軸受座・接着界面について、元の円筒寸法から直径差、中心ずれ、軸方向嵌合長を計算する。公差・温度・実組立適合が欠測のため、最悪公差区間はnull。名目接触を圧入・接着強度・製造承認と混同しない。
