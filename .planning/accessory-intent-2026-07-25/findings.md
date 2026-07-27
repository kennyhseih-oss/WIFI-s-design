# 图片识别阶段规则调研

## 证据

- `server.py` 的 `OBJECT_TYPE_TAXONOMY`/`default_taxonomy` 当前“饰品”子类为摆件、器皿、托盘、烛台、镜子、靠垫、地毯、其他饰品。
- `build_classification_prompt` 与紧凑重试提示都把饰品描述为摆件/器皿/装饰物，没有明确“单件抠图”和“带空间场景”的区别。
- `normalize_object_type` 会按当前 taxonomy 处理模型的 `object_type`；用户已明确不因识别示例新增“抱枕/饰品意向图”，没有对应子类时使用“其他”。
- 用户给出的示例体现了透明背景单件图和带空间背景场景图的识别差异；它们不是长期固定类目，最终只能使用当前 taxonomy，没有对应类目就归入“其他”。
