# EmpaAva 上游環境與模型

[回到助教重現指南](REPRODUCE.md) · [小組 GitHub](https://github.com/evilgreen/empaava-g-code) · [上游固定版本](https://github.com/1114531938/EmpaAva_System/tree/19e2d7f2309e7d716d61a8d9d01a6d2d9a2da411)

只核對報告中的數據時，請直接使用 [REPRODUCE.md](REPRODUCE.md) 的 CPU 驗證流程。以下是**重新生成**用的環境。三條路徑可獨立操作。

| 目標 | 依序準備 | 不必啟動 |
|---|---|---|
| 文字合成固定音色，再做 B0/G 對照成片 | 1、2、3、4、5，再回到 [REPRODUCE.md](REPRODUCE.md) | Booth、AvaMERG、常駐渲染服務 |
| 使用 306 動作或產生 44 幀合成範例，重測四種解析度 | 1、2、3.2、3.4、5，再前往[解析度操作](experiments/resolution_optimization/README.md) | 語音合成、DEEPTalk 推論、Booth |
| 語音辨識與使用者校正 | 1、6，再前往[兩站操作](modules/user_review/README.md) | DEEPTalk、Gaussian 渲染器、AvaMERG |

下列 Linux / Bash 設定依本組實驗紀錄、版本清單和上游程式整理。已檢查指令語法並在 CPU 上驗證範例動作合併，未在全新 GPU 主機從頭重裝。不同 GPU、驅動程式、二進位套件與外部模型服務可能產生差異。語意分析止於回覆策略。嘴形實驗直接指定回覆，渲染實驗則固定動作。三項都用不到原論文的 AvaMERG Task 1 微調權重，本組未在下列分卷中找到該權重。

## 1. 取得固定版本及主包與補丁

從本庫根目錄（交件包中的 `code/`）開始。將上游程式安裝在**另一個全新目錄**，不要使用正在服務或已有修改的工作副本。建議選擇不含空格的本機路徑。若已有同版本環境，保留原檔，從本庫根目錄執行 `export CODE="$(pwd -P)"`，再設定第 2 節變數並核對需要的元件。

```bash
export CODE="$(pwd -P)"
test -f "$CODE/pyproject.toml"
git clone https://github.com/1114531938/EmpaAva_System.git "$CODE/../EmpaAva_System"
cd "$CODE/../EmpaAva_System"
git checkout --detach 19e2d7f2309e7d716d61a8d9d01a6d2d9a2da411
export SYSTEM="$(pwd -P)"
export AVATAR_SYSTEM_ROOT="$SYSTEM" PROJECT_ROOT="$SYSTEM"
cat models/manifest.json
```

[上游 Release](https://github.com/1114531938/EmpaAva_System/releases/tag/runtime-assets-2026-07-01) 另外發佈權重、角色點雲和容器。先確認 [使用規範](https://github.com/1114531938/EmpaAva_System/blob/19e2d7f2309e7d716d61a8d9d01a6d2d9a2da411/RESPONSIBLE_USE.md)、[第三方授權](https://github.com/1114531938/EmpaAva_System/blob/19e2d7f2309e7d716d61a8d9d01a6d2d9a2da411/THIRD_PARTY_LICENSES.md) 及各素材的取得條件。確認有權取得並接受條款後，才在上游目錄執行下列下載。請勿將下載物、語音、角色、金鑰或實驗輸入提交至公開庫。

需 Git、curl、GNU tar、zstd、sha256sum 和網路。本組當次量得分卷共 27.36 GiB，解開的檔案內容共 35.65 GiB。裝環境、編譯和產生影片還需要額外空間。[上游安裝指南](https://github.com/1114531938/EmpaAva_System/blob/19e2d7f2309e7d716d61a8d9d01a6d2d9a2da411/README.md#installation) 建議為完整系統預留約 140 GB。

**務必設定分卷前綴。** [下載器](https://github.com/1114531938/EmpaAva_System/blob/19e2d7f2309e7d716d61a8d9d01a6d2d9a2da411/scripts/download_runtime_assets.sh) 的預設檔名以 `EmpaAva_System` 開頭，[實際分卷](https://github.com/1114531938/EmpaAva_System/releases/expanded_assets/runtime-assets-2026-07-01) 卻以 `avatar-system-full` 開頭。以下一次呼叫會依序驗證並解開主包與 patch1，跳過不需要的完整虛擬環境安裝。

```bash
cd "$SYSTEM"
export AVATAR_RUNTIME_REPO=1114531938/EmpaAva_System
export AVATAR_RUNTIME_RELEASE_TAG=runtime-assets-2026-07-01
export AVATAR_RUNTIME_ASSET_PREFIXES='avatar-system-full-runtime-assets avatar-system-full-runtime-assets-patch1'
export AVATAR_RUNTIME_SHA_FILE=sha256sums.patch1.txt
export EMPAAVA_CACHE_DIR="$SYSTEM/runtime/cache/downloads"
AVATAR_RUNTIME_REBUILD_VENVS=0 bash scripts/download_models.sh --accept-licenses
(
  cd "$EMPAAVA_CACHE_DIR/$AVATAR_RUNTIME_RELEASE_TAG" || exit 1
  echo 'ff81819a92d79984a2528ee75504fc60bdce9703b3a8fd20029f132d4c2b2f05  sha256sums.patch1.txt' | sha256sum -c -
  grep -c 'avatar-system-full-runtime-assets.tar.zst.part-' sha256sums.patch1.txt
  grep -c 'avatar-system-full-runtime-assets-patch1.tar.zst.part-' sha256sums.patch1.txt
)
```

兩個計數應分別為 51 與 6。若重開終端，請從本庫根目錄先執行 `export CODE="$(pwd -P)"` 再設定第 2 節的變數。只做 Booth 請跳至第 6 節。

## 2. 設定主機路徑與直譯器

以下假設 `EmpaAva_System/` 與本組的 `code/` 或 `empaava-g-code/` 位於同一層。另有安裝位置時，只需把 `SYSTEM` 換成實際絕對路徑。每個執行階段請用對應環境，勿將 DEEPTalk 的 NumPy 或 Hydra 版本裝進 G 控制器的 Python。

```bash
cd "$CODE"
export SYSTEM="$(cd "$CODE/../EmpaAva_System" && pwd -P)"
export AVATAR_SYSTEM_ROOT="$SYSTEM" PROJECT_ROOT="$SYSTEM"
export EV_ROOT="$SYSTEM/integrations/emotivoice"
export DT_ROOT="$SYSTEM/integrations/deeptalk"
export GS_ROOT="$SYSTEM/integrations/gaussian_avatar"
export EV_PY="$EV_ROOT/.EmotiVoice/bin/python"
export DT_PY="$SYSTEM/runtime/cache/venvs/deeptalk/bin/python"
export GS_PY="$GS_ROOT/.GSavatar_glibc/bin/python"
export HF_HOME="$SYSTEM/runtime/cache/hf"
export MODELSCOPE_CACHE="$SYSTEM/runtime/cache/modelscope"
export XDG_CACHE_HOME="$SYSTEM/runtime/cache/xdg"
export NLTK_DATA="$SYSTEM/runtime/cache/nltk_data"
export PYTHONNOUSERSITE=1 PYTHONHASHSEED=42
export AVATAR_FFMPEG="$(command -v ffmpeg)" AVATAR_FFPROBE="$(command -v ffprobe)"
ffmpeg -version | head -n 1
ffprobe -version | head -n 1
```

本組使用主機 FFmpeg/FFprobe 6.1.1，避免相依於上游快取內的容器包裝腳本。`EV_PY`、`DT_PY` 和 `GS_PY` 都是完整的 Python 執行檔路徑。自備環境可直接覆寫三個變數。下列安裝段落僅用於對應目錄尚未建立的新副本，每一段成功後再進下一段。

## 3. 個別元件安裝

### 3.1 EmotiVoice（只有文字轉語音需要）

使用 Python 3.12 和 CPU，另裝 `soundfile`、`scipy` 供語音讀寫和重採樣。固定音色由 `apps/booth/digital_humans.json` 的角色對應決定。

```bash
python3.12 -m venv "$EV_ROOT/.EmotiVoice"
"$EV_PY" -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0
"$EV_PY" -m pip install numpy==2.2.6 scipy==1.16.3 soundfile==0.13.1 \
  numba==0.61.2 yacs==0.1.8 transformers==4.45.2 huggingface-hub==0.26.5 \
  tokenizers==0.20.3 sentencepiece==0.2.1 safetensors==0.5.3
(
  cd "$EV_ROOT" || exit 1
  test -s outputs/prompt_tts_open_source_joint/ckpt/g_00140000 &&
  test -s outputs/style_encoder/ckpt/checkpoint_163431 &&
  test -s WangZeJun/simbert-base-chinese/model.safetensors &&
  "$EV_PY" -c 'import soundfile, scipy, numpy; from tts_worker import EmotiVoiceEngine'
)
```

### 3.2 DEEPTalk 與 Gaussian 共用的基礎安裝

本組嘴形實驗使用 RTX 5090，原生 Linux、Python 3.10、CUDA 12.8 與 PyTorch 2.7.1+cu128。請備妥相容的 NVIDIA 驅動、CUDA toolkit（含 nvcc 和標頭檔）、C++ 編譯器、make、Python 的 venv 及開發標頭。開始編譯時 GPU 須可見。這組設定不代表解析度實驗伺服器的 GPU 型號。

```bash
nvidia-smi
nvcc --version
export MAX_JOBS=2
export CUDA_HOME="$(dirname "$(dirname "$(readlink -f "$(command -v nvcc)")")")"
mkdir -p "$SYSTEM/runtime/cache/venvs"
cat > "$SYSTEM/runtime/cache/venvs/group5-constraints.txt" <<'VERSIONS'
numpy==1.23.5
scipy==1.11.4
torch==2.7.1
torchvision==0.22.1
torchaudio==2.7.1
huggingface-hub==0.23.5
opencv-python==4.9.0.80
VERSIONS
export GROUP_CONSTRAINTS="$SYSTEM/runtime/cache/venvs/group5-constraints.txt"
install_group5_base() (
  set -e
  test ! -e "$1"
  python3.10 -m venv "$1"
  py="$1/bin/python"
  "$py" -m pip install pip==24.0 setuptools==69.5.1 wheel==0.43.0 Cython==3.0.8 numpy==1.23.5 ninja
  "$py" -m pip install --index-url https://download.pytorch.org/whl/cu128 \
    torch==2.7.1+cu128 torchvision==0.22.1+cu128 torchaudio==2.7.1+cu128
  "$py" -m pip install -c "$GROUP_CONSTRAINTS" --no-build-isolation chumpy==0.70
  "$py" -c 'import torch; assert torch.ones(1, device="cuda").sum().item()==1.0; print(torch.cuda.get_device_name())'
)
```

啟動新 Bash 時函式不會自動載入。下兩段依需求執行，避免建置用不到的環境。

### 3.3 DEEPTalk（已有合併動作或只測解析度可跳過）

```bash
install_group5_base "$SYSTEM/runtime/cache/venvs/deeptalk"
"$DT_PY" -m pip install -c "$GROUP_CONSTRAINTS" \
  librosa==0.9.2 numba==0.58.1 fairseq==0.12.2 hydra-core==1.0.7 \
  transformers==4.24.0 einops==0.7.0 timm==0.9.16 imageio==2.19.3 \
  trimesh==4.0.8 pyrender==0.1.45 opencv-python==4.9.0.80 smplx==0.1.28 \
  modelscope==1.12.0 datasets==2.17.1 pyarrow==15.0.0 yacs==0.1.8 \
  scikit-learn==1.3.2 matplotlib==3.7.5 pyyaml pydub==0.25.1 \
  jamo soundfile==0.12.1 kaldiio torch-complex sentencepiece jieba pytorch-wpe \
  editdistance oss2 umap-learn==0.5.5 jaconv tensorboardX
```

### 3.4 GaussianAvatar（輸出影片及解析度測試需要）

從 Release 中的兩個 CUDA 擴充原始碼目錄進行編譯。用暫存副本排除原機器遺留的中間檔。

```bash
install_group5_base "$GS_ROOT/.GSavatar_glibc"
(
  set -e
  cd "$GS_ROOT"
  for inc in "$GS_ROOT"/.GSavatar_glibc/lib/python3.10/site-packages/nvidia/*/include
  do
    export CPATH="$inc${CPATH:+:$CPATH}"
  done
  export NVCC_PREPEND_FLAGS='--pre-include cfloat'
  "$GS_PY" -m pip install -c "$GROUP_CONSTRAINTS" --no-build-isolation \
    tqdm matplotlib==3.7.5 scipy tensorboard fvcore iopath plyfile tyro roma \
    opencv-python==4.9.0.80 pyyaml
  build_src="$(mktemp -d)"
  tar --exclude=build --exclude=.git --exclude='*.egg-info' -cf - \
    submodules/diff-gaussian-rasterization submodules/simple-knn | tar -xf - -C "$build_src"
  "$GS_PY" -m pip install -c "$GROUP_CONSTRAINTS" --no-build-isolation \
    "$build_src/submodules/diff-gaussian-rasterization" "$build_src/submodules/simple-knn" \
    git+https://github.com/NVlabs/nvdiffrast.git@253ac4fcea7de5f396371124af597e6cc957bfae
  "$GS_PY" -m pip check
)
```

## 4. DEEPTalk 與 FunASR 的相依版本

本組採用的 fairseq 需 Hydra 1.0.7，FunASR 使用 Hydra 1.3.2。為了同時保留兩者，在獨立程序載入上游 emotion2vec 權重，將其參數存成一份本機快取。不要把以下 `PYTHONPATH` 設成全域變數。

```bash
export FA_DIR="$SYSTEM/runtime/cache/group5-funasr"
"$DT_PY" -m pip install --target "$FA_DIR" --no-deps \
  funasr==1.1.16 hydra-core==1.3.2 omegaconf==2.3.0 antlr4-python3-runtime==4.9.3
PYTHONPATH="$FA_DIR" "$DT_PY" - <<'PY'
from pathlib import Path
import os, torch
from funasr import AutoModel
cache = Path(os.environ["SYSTEM"]) / "runtime/cache"
src = cache / "modelscope/iic/emotion2vec_base_finetuned"
assert (src / "configuration.json").is_file()
model = AutoModel(model=str(src), check_latest=False, disable_update=True)
with (cache / "group5_finetuned.pt").open("xb") as f:
    torch.save(model.model.state_dict(), f)
PY
```

下段只在新上游副本執行一次。它會核對版本與工作目錄，然後修改三個上游檔案以便從本機快取載入上述參數。原本的參數篩選和模型載入邏輯維持不變。已有相容的 DEEPTalk 環境可跳過這段。

```bash
(
  set -e
  cd "$SYSTEM"
  test "$(git rev-parse HEAD)" = 19e2d7f2309e7d716d61a8d9d01a6d2d9a2da411
  git diff --exit-code --quiet HEAD -- integrations/deeptalk/DEE/models
  test -s runtime/cache/group5_finetuned.pt
  "$DT_PY" - <<'PY'
from pathlib import Path
import re
changes = {}
for name in ("lipsync_model.py", "model.py", "prob_models.py"):
    path = Path("integrations/deeptalk/DEE/models") / name
    s = path.read_text(encoding="utf8")
    assert s.count("from funasr import AutoModel") == 1
    s = s.replace("from funasr import AutoModel", "from pathlib import Path")
    if name != "lipsync_model.py":
        s, n = re.subn(
            r"(?ms)^( +)finetuned_model = AutoModel\(\n.*?^\1finetuned_model_state_dict = finetuned_model\.model\.state_dict\(\)",
            r'\1finetuned_model_state_dict = torch.load(Path(__file__).resolve().parents[4] / "runtime/cache/group5_finetuned.pt", map_location="cpu", weights_only=True)', s)
        assert n == 1
    compile(s, str(path), "exec")
    changes[path] = s
for path, s in changes.items():
    path.write_text(s, encoding="utf8")
PY
  cd "$DT_ROOT/DEEPTalk"
  "$DT_PY" -c 'from deeptalk_worker import DEEPTalkEngine'
)
```

## 5. 渲染前檢查

GaussianAvatar 使用角色點雲、FLAME 模板和網格資產。部分發佈包的兩個 FLAME 符號連結仍指向打包機的絕對路徑。以下程式只在該連結已失效、目標檔存在且來自同一份已取得的 VHAP 資產時重建連結。已有一般檔案或有效連結則保留。

```bash
(
  set -e
  cd "$GS_ROOT"
  "$GS_PY" - <<'PY'
from pathlib import Path
import os
for name in ("flame2023.pkl", "FLAME_masks.pkl"):
    target = Path("flame_model/assets/flame") / name
    source = Path("../vhap/asset/flame") / name
    if target.is_symlink() and not target.exists():
        assert source.is_file() and target.readlink().is_absolute()
        temp = target.with_suffix(".group5-link")
        temp.symlink_to(os.path.relpath(source, target.parent))
        temp.replace(target)
    assert target.is_file(), target
PY
  test -s media/306/point_cloud.ply
  test -s media/306/flame_param.npz
  "$GS_PY" -c 'import torch, gaussian_renderer, mesh_renderer, nvdiffrast.torch, simple_knn._C; assert torch.cuda.is_available()'
)
cd "$CODE"
```

完整 60 組另需角色 `2001`、`2002`、`2003` 各自的 `media/<ID>/point_cloud.ply` 和 `flame_param.npz`。回到[重現指南](REPRODUCE.md)依序取得文字、合成音色、預測與合併 FLAME 動作，再跑 G 及輸出影片。嘴形流程中的 [prepare_case.py](tools/prepare_case.py) 和 [render_pair.py](tools/render_pair.py) 直接呼叫上游程式，不占用常駐 worker 連接埠。要量測不同解析度，請改用[解析度實驗的常駐 worker 操作](experiments/resolution_optimization/README.md)。

## 6. 僅做使用者校正

此路徑以 Linux 或 WSL2 搭配 Apptainer、可見的 NVIDIA GPU 和已取得的模型執行。主機要有 `/usr/bin/python3`（3.10 至 3.12）、curl、瀏覽器及錄音權限。上游 `perception` 環境名稱及相依套件與本組模組不同。模組需容器內可用的 `perception310`，含 Whisper、FunASR、OpenAI SDK 和 FFmpeg。以下是依實驗所用 PyTorch 版本建立新環境的範例。既有環境只需執行最後的檢查。若容器沒有 Python 3.10 的 venv 支援，請在相同 Ubuntu 22.04、Python 3.10 的相容環境建立該路徑並驗證容器內可執行。

```bash
cd "$SYSTEM"
export IMAGE="$SYSTEM/runtime/containers/gaussianav_jammy"
export PERCEPTION="$SYSTEM/runtime/cache/venvs/perception310"
run_group5_container() {
  apptainer exec --nv -B "$SYSTEM:$SYSTEM" "$IMAGE" "$@"
}
run_group5_container python3.10 -m venv "$PERCEPTION"
run_group5_container "$PERCEPTION/bin/python" -m pip install \
  --index-url https://download.pytorch.org/whl/cu128 torch==2.7.1+cu128 torchaudio==2.7.1+cu128
run_group5_container "$PERCEPTION/bin/python" -m pip install \
  openai-whisper==20250625 funasr modelscope openai soundfile
run_group5_container "$PERCEPTION/bin/python" -c \
  'import torch, whisper, funasr, openai; assert torch.cuda.is_available()'
run_group5_container ffmpeg -version
test -s runtime/cache/xdg/whisper/small.pt
test -d runtime/cache/modelscope/models/iic/emotion2vec_plus_seed
python3 "$CODE/modules/user_review/install.py"
```

最後從上游根目錄分別啟動 [A 與 B](modules/user_review/README.md#啟動及比較)。預設使用 OpenRouter，須自備可用的 API 金鑰與模型。僅使用同意送往該服務的測試資料。回覆欄位和逐字稿可能隨錄音及模型版本變化。原始錄音與歷史請求未提供，無法由截圖還原同一次模型回應。
