# ALBA engineering workflow

- `main` は設計・モデル・検証証拠の正本。初期登録後の変更は原則として Issue → 作業ブランチ → Pull Request → レビュー → マージとする。
- 設計数値は `config/nominal.toml` とモデルから追跡可能にし、関連仕様・BOM・テストを同じPRで更新する。`results/` は生成結果であり、変更時は再生成する。
- `optimization/POLICY.md` とIssue #17の多目的設計探索方針に従う。550 gは参照値であり全候補共通の棄却条件ではない。候補間の比較条件と指標・単位・証拠を明示し、欠測をゼロにせず、安全/物理ゲートを緩和しない。部分モデルの条件付きfrontを完成機のfrontとして扱わない。
- `bash scripts/verify.sh` を実行し、回帰・負例・制約検証を記録する。依存関係は `simulation/requirements.txt` を参照する。CAD・探索の変更は `.github/workflows/cad-screen.yml` のテストと `python cad/verify_evidence.py` も実行する。
- P0 は安全性または物理成立性を妨げる課題、P1 は実機性能や信頼性の検証課題。Issue #1–#9 が現時点のハードウェアゲートを追跡する。
- `results/release_gate_status.txt` の OPEN は実測・メーカー選定・CAD 等の証拠をレビューするまで解除しない。シミュレーションPASSは製作承認・安全認証を意味しない。
- `MANIFEST.sha256` は初期設計パッケージの整合性証拠。設計パッケージを配布する場合は対象ファイルとハッシュを再生成する。
- 公開リポジトリには個人情報、認証情報、非公開の取引先資料を登録しない。
