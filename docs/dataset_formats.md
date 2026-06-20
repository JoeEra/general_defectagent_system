# Dataset Formats

当前 M3 支持两种最小格式，用于打通数据接入、体检和训练规划。

## Folder Classification

```text
dataset/
  scratch/
    a.jpg
  crack/
    b.jpg
  OK/
    c.jpg
```

`DatasetRepository.validate()` 会统计图片总数、类别分布、重复文件 hash，并生成内部 manifest CSV。

## Zip Folder Classification

```text
dataset.zip
  scratch/a.jpg
  crack/b.jpg
  OK/c.jpg
```

体检时会解压到：

```text
data/platform_runtime/datasets/{dataset_version_id}
```

## 后续预留

- CSV classification
- YOLO detection
- COCO detection/segmentation
- VOC detection
- Mask segmentation
- Anomaly good-only

这些格式的解析器会逐步放入 `backend/app/services/dataset_service.py` 或独立 converter/profiler 模块。
