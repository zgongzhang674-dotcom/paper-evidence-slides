# 第六题调研与方案选择

日期：2026-12-11。题目：ppt-c7b80f0d / ARMI:2611.000071v2。

本次版本1.2.0。此前1.0.0正式提交155575，最终74.6667（平台API量表100）；只收到总分与概括建议，无分项扣分依据。1.1.0未正式提交，其中改进整合进本版。研究、独立本地试跑及实际成品对照见 VALIDATION.md；本版发布时尚无官方成绩。

## 实际阅读的资料

| 来源 | 阅读范围与核心思想 | 优点、边界及本题调整 |
| --- | --- | --- |
| [PPTAgent, 2025](https://arxiv.org/html/2501.03936v3) | 第 2.2、2.3 节：分析参考页的功能和内容槽位，再通过编辑动作生成页面。第 3 节区分内容、设计、连贯性。 | 适合给定母版的任务。采用模板清点、页级计划、保留布局的编辑；不引入完整模型服务，也不把其论文指标当作本作品成绩。 |
| [DeepPresenter, 2026](https://arxiv.org/html/2602.22839v1) | 第 2.1–2.3 节：内容研究和页面制作分阶段，实际渲染结果驱动修订。 | 采用可见产物检查，不仅检查代码。其自由 HTML 生成路线不保证原 PPTX 母版，所以本题采用 OOXML 原包保留。未复现其模型或评分。 |
| [Paper2Slides](https://github.com/HKUDS/Paper2Slides) | README 的四阶段流程、checkpoint/resume、RAG 与快速模式、依赖配置。 | 借鉴提取、计划、生成分阶段落盘。公开描述的来源链接仍需逐项核验；图像生成和外部 API 不是本题模板编辑的必要依赖。本次未运行上游 API。 |
| [Penn State 演示研究](https://www.writing.engr.psu.edu/research.html) | 作者研究综述和同讲稿不同页面结构的实验说明。 | 借鉴主张加视觉证据，讲稿补充条件与过渡。不能将教育实验结果外推为本 Skill 的实测增益；主题页和未确定问题不强造结论。 |
| [Microsoft PresentationML](https://learn.microsoft.com/en-us/office/open-xml/presentation/structure-of-a-presentationml-document) | 文档结构、slide/master/layout/theme/notes 关系。 | 据真实 presentation 顺序和 relationship 定位，保留原母版与主题；不能把 slideN 文件名当放映顺序。复杂动画等仍需目标软件验证。 |
| [PyMuPDF 图片与裁剪](https://pymupdf.readthedocs.io/en/latest/recipes-images.html) | 页面渲染、clip、dpi、嵌入图片提取。 | 图表可能含矢量、图例和标题，优先裁剪原页完整图表并保存页码和 bbox；图像裁剪不冒充原生可编辑数据图。 |
| [LibreOffice 转换参数](https://help.libreoffice.org/latest/en-US/text/shared/guide/convertfilters.html) | convert-to/outdir 与格式过滤器。 | 从最终 PPTX 实际导出 PDF，再逐页 PNG。记录版本、命令、失败日志；渲染通过不等同于科学正确，也不等同于已在 PowerPoint 播放。 |
| [JSON Schema 对象语义](https://json-schema.org/understanding-json-schema/reference/object) / [python-jsonschema](https://python-jsonschema.readthedocs.io/en/stable/validate/) | 原始 schema 验证、properties 与 required 的区别、嵌套和条件规则。 | 不发明固定结果结构，不把可选字段强制为必填；描述性合同需人工核对语义，外部 schema 不静默联网获取。 |
| [ResNet 作者原始报告](https://people.csail.mit.edu/kaiming/cvpr16resnet/cvpr2016_deep_residual_learning_kaiminghe.pdf) | 实际打开物理页9、13、16、18、21、26，与同论文汇报的问题、机制、结果页比较。 | 借鉴源图引导、直接曲线标注、单一主要结果与计算成本旁注。保留零基线和输入论文精度；作者稿与v1论文的COCO值及34层捷径配置呈现不同，不当作事实金标准。 |
| [Alley 2024 科研汇报实例](https://science.osti.gov/-/media/bes/efrc/pdf/ECN/2024/Alley---DOE-BES-Reps-2024-Science-Comm-Webinar.pdf) | 物理页3、5，每页两张，实际查看研究故事、主张标题和视觉证据。 | 用主张和证据组织页序，口头说明放备注；不复制参考稿的视觉模板，也不声称复现其教育实验。 |

## 整合方案

明确问题：逐页主张、图表、数字与来源之间可复核，同时保持指定 PPTX 的母版和可编辑对象。

采用“原始输入清点 → 有定位的证据账本 → 主张与证据页计划 → 原包编辑 → 实际导出 → 科学和视觉复核”。给 Agent 一个轻量可运行工具，机械处理页顺序、关系、备注、表格、裁剪、版本及检查；科学主线和图表适配由 Agent 读取真实输入后决定，不从标签猜答案。

不依赖本机私有模板、额外模型密钥或某个厂商的专属文档运行时。平台读取 environment/resources.yaml 后选用可用的提取和渲染工具。未知 output_contract 原样读取并逐字段履行，不用固定示例覆盖。

## 验证计划和比较边界

本地用清楚标注的合成科研材料验证新建、原稿修改、母版/主题保留、原生表格与备注、证据定位、真实 PDF/PNG、重复运行、错误输入拦截。可取得的公开 PDF仅验证实际解析，不作为预制正式答案。

完成相同原论文、模板、语言、8分钟和7页约束下的两组独立Agent试跑，各一次：基础组不读取参赛Skill，Skill组读取冻结版本，均不看既有答案或作者PPT。逐张查看真实PPT导出页后，再对照上述作者报告和Alley实例的实际页面，之后才反馈修订。初试输出与反馈修订输出分别冻结。启动时间不同、共享机器、非官方DeepSeek重复实验，只报告具体差距和局限，不合成质量分或效率增益。

## 下载与次数

- CLI 0.1.61；官网 install.sh 当前指向同版本，SHA256 为 e95c714d70d4e9f5875ec1ea55fefe512d3c56b53724b64e7d483031231f6648。
- auth status: authenticated=true；不保存任何凭证。
- 下载成功，datasets=[]。资源只有名称和类型，未提供可用链接。environment/resources.yaml、正式论文、模板和 3 个案例尚不可见。
- 首次查询本题 attempt list 为空；1.0.0随后占用第1次机会。此记录不代替当前配额，后续提交前由CLI重新核对。正式提交记录保存在本地题目台账，不把轮次或候选测试当成新的正式机会。
