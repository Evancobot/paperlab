"""工程文件 .pflab：zip 容器，内含 project.json + data/*.parquet + graphs/*.json。"""

from __future__ import annotations

import io
import json
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .dataset import Dataset

PROJECT_VERSION = 1
PF_EXT = ".pflab"


@dataclass
class Project:
    datasets: list[Dataset] = field(default_factory=list)
    graphs: list[dict] = field(default_factory=list)  # PlotSpec 的 JSON 表示，M1 使用
    path: Path | None = None

    def add_dataset(self, ds: Dataset) -> None:
        self.datasets.append(ds)

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        if path.suffix.lower() != PF_EXT:
            path = path.with_suffix(PF_EXT)
        manifest = {
            "version": PROJECT_VERSION,
            "app": "PaperLab",
            "datasets": [ds.to_dict() for ds in self.datasets],
            "graphs": self.graphs,
        }
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            zf.writestr("project.json", json.dumps(manifest, ensure_ascii=False, indent=2))
            for i, ds in enumerate(self.datasets):
                buf = io.BytesIO()
                # pyarrow 引擎；对象列统一转 string，避免 mixed dtype 写入失败
                df = ds.df.copy()
                for col in df.columns:
                    if df[col].dtype == object:
                        df[col] = df[col].astype("string")
                df.to_parquet(buf, index=True, engine="pyarrow")
                zf.writestr(f"data/dataset_{i}.parquet", buf.getvalue())
            for i, spec in enumerate(self.graphs):
                zf.writestr(f"graphs/graph_{i}.json", json.dumps(spec, ensure_ascii=False, indent=2))
        self.path = path
        return path

    @classmethod
    def load(cls, path: str | Path) -> "Project":
        path = Path(path)
        with zipfile.ZipFile(path, "r") as zf:
            manifest = json.loads(zf.read("project.json").decode("utf-8"))
            datasets: list[Dataset] = []
            for i, meta in enumerate(manifest["datasets"]):
                parquet_name = f"data/dataset_{i}.parquet"
                if parquet_name in zf.namelist():
                    df = pd.read_parquet(io.BytesIO(zf.read(parquet_name)), engine="pyarrow")
                else:
                    df = pd.DataFrame()
                from .dataset import ColumnMeta

                metas = [ColumnMeta.from_dict(c) for c in meta["columns"]]
                datasets.append(Dataset(df, name=meta.get("name", f"DataSet{i + 1}"), metas=metas))
            graphs = manifest.get("graphs", [])
        proj = cls(datasets=datasets, graphs=graphs, path=path)
        return proj
