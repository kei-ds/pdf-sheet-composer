# PDF Sheet Composer · pdf拼接

**[下载 Windows x64 免安装版 / Download for Windows x64 (ZIP)](https://github.com/kei-ds/pdf-sheet-composer/releases/latest/download/PDF-Sheet-Composer-Windows-x64.zip)** · [版本说明与校验文件 / Release notes and checksums](https://github.com/kei-ds/pdf-sheet-composer/releases/latest)

[简体中文](#简体中文) · [English](#english) · [布局 / Layouts](#layouts) · [开发 / Development](#development)

把多份 PDF 排成带页码的讲义。选择每张纸放几页，预览排版，再合并或分别导出。文件始终在本机处理。

Turn PDFs into numbered handouts on Windows. Choose how many pages fit on each sheet, preview the result, then export one combined PDF or a separate file for each input. All processing happens locally.

![4 份 PDF 共 36 页，四合一后为 9 页。Four PDFs with 36 pages laid out on 9 sheets.](docs/preview.png)

## v1.2.0

新增封面编辑、底部页码和自定义文件名。打印讲义时，可让目录跳过封面和目录页，从正文第 1 页开始标注页码。

Design a cover, print page numbers and choose the output filename. You can start numbering at 1 on the first body sheet and use the same numbers in the table of contents.

![封面编辑器中的文字、图片和居中工具 / Cover editor with text, image and alignment controls](docs/cover-editor.png)

[所有版本 / All releases](https://github.com/kei-ds/pdf-sheet-composer/releases) · [v1.1.0](https://github.com/kei-ds/pdf-sheet-composer/releases/tag/v1.1.0) · [v1.0.0](https://github.com/kei-ds/pdf-sheet-composer/releases/tag/v1.0.0)

## 简体中文

### 快速开始

下载 [Windows x64 免安装包](https://github.com/kei-ds/pdf-sheet-composer/releases/latest/download/PDF-Sheet-Composer-Windows-x64.zip)，解压后双击 `pdf拼接.exe`，无需安装 Python。GitHub 自动生成的 `Source code` 压缩包只含源码，适合[自行运行或打包](#development)。

1. **添加文件。** 拖入 PDF 或文件夹，也可以点击“添加 PDF”多选。添加文件夹时只读取当前层级。
2. **确认顺序。** 每批新文件按文件名中的数字排序，追加到列表末尾。用“上移”和“下移”调整顺序，双击文件名跳到它在预览中的起始页。
3. **选择布局。** 默认每张纸排 8 页。点击“4合1”可切换为四宫格。原页从左到右、从上到下排列，编号放在内容下方。最后一张没排满的位置留白。
4. **预览并导出。** 用滚轮或 Page Up、Page Down 翻页。点击“导出 PDF”，默认保存到第一份 PDF 所在目录下的 `拼版输出` 文件夹。遇到同名文件会自动加序号。

### 封面和正文页码

- 勾选“制作封面”，输入多行文字，选择字体、字号（8–120 磅）和加粗样式，或插入一张 PNG/JPEG 图片。可以只用文字或图片。点击“应用封面”保存本次设置，再点“编辑封面”可修改。图片保持比例，文字过长时会自动缩小。
- 在封面预览中拖动文字或图片，靠近纸张中线时自动吸附。可取消“自动吸附中线”，也可选中对象后点“水平居中”或“垂直居中”。点击“自动排版”会恢复上下排列并整体居中。使用“图片大小”滑杆可按比例缩放图片。
- 封面位于目录之前，始终不计页码。分别导出时，各文件使用同一封面。
- 勾选“生成目录”后可选择“目录不计页码”。选中后正文从 1 开始，目录列出的页码和页脚同步调整。若还要打印页码，请勾选“底部页码”。例如封面 1 页、目录 2 页、正文 4 页，预览中第 4 页的页脚为 `1 / 4`。

### 输出文件名

导出前在窗口底部修改文件名，扩展名会自动补齐。多份单独导出时输入“讲义”可得到“讲义_01.pdf”“讲义_02.pdf”等，留空则沿用按原文件名生成的名称。

### 合并、分页和编号

**底部页码** 默认关闭，可以独立于“生成目录”使用。勾选后，每页底部居中显示“当前页 / 总页数”。默认计入目录页。例如目录占 1 页、正文占 4 页时，第一张正文底部显示 `2 / 5`。选择“每份文件从 1 编号”只影响原页编号，合并后的页脚仍连续计数。单独导出时，各份 PDF 的页脚都从 1 开始。

**生成目录** 默认关闭。勾选后，预览和导出文件的正文前会增加可打印的目录，列出每份 PDF 的文件名、原页编号和拼接后页码。页码默认包含目录自身，点击导出文件中的条目可跳转到对应起始页。多份文件共用同一张纸时，页码范围会重叠。单独导出时，每份 PDF 都有自己的目录。

默认按列表顺序合并，跨文件连续排版和编号，并按源文件名创建书签。合并时可以分别控制分页和编号。

| 选项 | 效果 |
| --- | --- |
| 每份文件另起一页 | 下一份文件从新的一张纸开始，上一张的空位保留 |
| 每份文件从 1 编号 | 每到一份新文件就重新编号，无需另起一页 |
| 每份单独导出 | 每份输入生成一个 PDF，各自从 1 编号 |

例如，把一份 5 页和一份 3 页的文件按顺序设为“4合1”，默认会得到 2 页的 `合并_4合1.pdf`。勾选“每份文件另起一页”后，第二份文件从第 3 张纸开始，共输出 3 页。

### 预览和打印

- 预览上方显示纸张方向和实际宽高。“适应窗口”会把整张纸缩放到预览框内。切换到“统一比例”，可以比较 A4 和 A3 的实际大小差异。
- 横版课件在“6合1”和“8合1”下默认使用竖纸，分别排成 2 列 × 3 行和 2 列 × 4 行。切换布局会重置排列方式，但保留选定的纸张大小和手动指定的方向。
- 打印时选择与导出文件一致的纸张，并将打印机的“每张纸打印页数”设为 **1**，以免再次缩小内容。

**使用限制。** 需要打开密码的 PDF 请先解锁。输出主要用于阅读和打印，批注与表单会尽量保留可见外观。交互式表单、链接和数字签名不会迁移，请保留原件。

## English

### Quick start

Download the [portable Windows x64 ZIP](https://github.com/kei-ds/pdf-sheet-composer/releases/latest/download/PDF-Sheet-Composer-Windows-x64.zip), extract it, and double-click `pdf拼接.exe`. No Python installation is required. GitHub’s **Source code** archives are for [running or building from source](#development). The interface is in Simplified Chinese. The steps below include the labels you’ll see on screen.

1. **Add files.** Drag PDFs or folders into the window, or click **添加 PDF** to select multiple files. Folder imports skip subfolders.
2. **Check the order.** Each new batch is sorted by the numbers in its filenames and appended to the list. Use **上移** and **下移** to move a file up or down. Double-click a filename to preview its first sheet.
3. **Choose a layout.** The default is eight pages per sheet. Select **4合1** for a 2 × 2 grid. Pages run left to right, then top to bottom. Each page number sits below its content. Unused slots on the last sheet stay blank.
4. **Preview and export.** Scroll or use Page Up and Page Down to browse the sheets. Click **导出 PDF**. The default output folder is `拼版输出` next to the first input file. If a filename already exists, the app adds a numeric suffix.

### Cover and body numbering

- Select **制作封面** to add a cover. Enter a multiline title, choose a font, size (8–120 pt) and bold style, or insert one PNG or JPEG. Text and image can be used independently. Select **应用封面** to apply and **编辑封面** to edit.
- Drag the text or image in the cover preview. Objects snap to the page centerlines unless you turn off **自动吸附中线**. Use **水平居中** or **垂直居中** to center the selected object, **自动排版** to restore a centered stack, and **图片大小** to scale the image.
- The cover comes before the contents and is always unnumbered. Separate exports share the same cover.
- With **生成目录** enabled, select **目录不计页码** to start numbering at 1 on the first body sheet. The contents ranges follow this setting. Enable **底部页码** to print the numbers. With a cover, two contents pages and four body sheets, the fourth page in the preview reads `1 / 4`.

### Output filenames

Edit **文件名** before exporting. The app adds the PDF extension. For separate exports, enter a common base name to get files such as `Notes_01.pdf` and `Notes_02.pdf`, or leave it blank to keep the generated names.

### Merging and numbering

**底部页码 (Page numbers)** is off by default and works with or without a table of contents. The centered footer shows the current page and total page count, including contents pages by default. With one contents page and four sheets of material, the first sheet reads `2 / 5`. Restarting source labels does not reset the footer. Separate exports each start at 1.

**生成目录 (Table of contents)** is off by default. Enable it to add a printable contents section to the preview and exported PDF. Each entry lists the filename, the numbers printed beneath the source pages, and the final PDF page range, including the contents pages by default. Click an entry in the exported PDF to jump to its first sheet. Ranges can overlap when files share a sheet. Separate exports each get their own table of contents.

By default, the app combines files in list order, fills sheets across file boundaries, and numbers pages continuously. It also creates a bookmark for each source file. When merging, you can change sheet breaks and numbering independently.

| Control | Effect |
| --- | --- |
| 每份文件另起一页 | Start each file on a new sheet, leaving any unused slots blank. |
| 每份文件从 1 编号 | Restart numbering at 1 for each file without forcing a sheet break. |
| 每份单独导出 | Save one PDF per input, each numbered from 1. |

For example, a five-page PDF followed by a three-page PDF fits on two sheets with **4合1**. The result is named `合并_4合1.pdf`. Select **每份文件另起一页** to start the second file on a third sheet.

### Preview and printing

- The preview shows the paper orientation and dimensions in millimetres. **适应窗口** fits the sheet to the window. Choose **统一比例** to compare paper sizes at the same scale.
- For landscape slides, the six-up and eight-up presets default to portrait paper with two columns and three or four rows. Changing presets resets the grid to automatic and keeps your paper size and any manually selected orientation.
- When printing, match the paper size to the exported PDF and select **one page per sheet** in the print dialog. The PDF already contains the grid.

**Limitations.** Unlock password-protected PDFs before importing them. The exported handout is intended for reading and printing. The app tries to preserve the visible appearance of annotations and form fields. Interactive forms, links and digital signatures do not carry over. Keep the original files.

<a name="layouts"></a>

## 布局与纸张 / Layouts and paper sizes

| 每张原页数 / Pages per sheet | 列 × 行 / Columns × rows |
| --- | --- |
| 2 | 1 × 2, 2 × 1 |
| 3 | 1 × 3, 3 × 1 |
| 4 | **2 × 2**, 1 × 4, 4 × 1 |
| 6 | 2 × 3, 3 × 2 |
| **8（默认 / Default）** | 2 × 4, 4 × 2 |
| 9 | 3 × 3 |
| 12 | 3 × 4, 4 × 3 |
| 16 | 4 × 4 |

| 纸张 / Paper | 竖向 / Portrait (mm) | 横向 / Landscape (mm) |
| --- | --- | --- |
| A4 | 210 × 297 | 297 × 210 |
| A3 | 297 × 420 | 420 × 297 |
| Letter | 215.9 × 279.4 | 279.4 × 215.9 |

<a name="development"></a>

## 开发 / Development

### 从源码运行 / Run from source

在 Windows 上安装带 Tcl/Tk 的 Python 3.12，然后在项目根目录打开 PowerShell。

Install Python 3.12 with Tcl/Tk on Windows, then open PowerShell in the repository root.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

### 运行测试 / Run tests

测试使用临时生成的 PDF，检查布局、纸张尺寸、编号、重名处理和界面显示。界面测试会短暂打开窗口。

Tests generate temporary PDFs to check layouts, paper dimensions, numbering, filename collisions and the interface. GUI tests briefly open windows.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

### 打包 Windows 程序 / Build the Windows executable

在同一虚拟环境中运行以下命令。打包结果为 `dist/pdf拼接.exe`。

Run these commands in the same environment. The build produces `dist/pdf拼接.exe`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\build.ps1 -Python .\.venv\Scripts\python.exe
```

### 项目结构 / Project structure

| 路径 / Path | 用途 / Purpose |
| --- | --- |
| [main.py](main.py) | 程序入口 / Application entry point |
| [pdf_sheet_composer/gui.py](pdf_sheet_composer/gui.py) | 文件队列、预览和后台导出 / File queue, preview and background export |
| [pdf_sheet_composer/impose.py](pdf_sheet_composer/impose.py) | 纸张尺寸、分页、编号和写入 / Paper sizing, pagination, numbering and PDF output |
| [pdf_sheet_composer/contents.py](pdf_sheet_composer/contents.py) | 目录分页、页码范围与跳转 / Contents pages, page ranges and links |
| [pdf_sheet_composer/cover.py](pdf_sheet_composer/cover.py) | 封面排版与渲染 / Cover layout and rendering |
| [pdf_sheet_composer/cover_editor.py](pdf_sheet_composer/cover_editor.py) | 封面预览、拖动与对齐 / Cover preview, dragging and alignment |
| [tests/](tests/) | 自动化测试 / Automated tests |
| [build.ps1](build.ps1) | Windows 打包脚本 / Windows build script |
| [windows.yml](.github/workflows/windows.yml) | Windows 测试与构建 / Windows CI checks |

### 依赖 / Dependencies

- **运行 / Runtime** — Tkinter, [tkinterdnd2](https://pypi.org/project/tkinterdnd2/), [PyMuPDF](https://pypi.org/project/PyMuPDF/1.26.7/)
- **构建 / Build** — [PyInstaller](https://pypi.org/project/pyinstaller/)
