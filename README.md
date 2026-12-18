# ra1nyxinMenu

在 Blender 侧栏里搭建场景：从天空、地形到雾、雨、灯光和植被，调好参数就可以生成，剩下的交给你继续创作 awa

[![Blender](https://img.shields.io/badge/Blender-4.2%2B-E87D0D?style=flat-square&logo=blender&logoColor=white)](https://www.blender.org/)
[![Release](https://img.shields.io/github/v/release/ra1nyxin/ra1nyxinMenuBlender?include_prereleases&style=flat-square&color=8b5cf6)](https://github.com/ra1nyxin/ra1nyxinMenuBlender/releases)
[![License](https://img.shields.io/github/license/ra1nyxin/ra1nyxinMenuBlender?style=flat-square&color=blue)](LICENSE)

当前版本：**0.2.0**

## 可以做什么

| 生成器 | 可调整的内容 |
| --- | --- |
| 天空 | 太阳高度、方位、角直径和强度，天空强度，空气、尘埃和臭氧密度，太阳开关和观察海拔 |
| 地面 | 平地、丘陵、山地，尺寸、网格密度、高度、噪声尺度、细节、随机种子、基础高度、边缘下降、平滑着色和颜色 |
| 体积雾 | 体积范围、高度、密度、颜色、各向异性以及噪声尺度、细节、粗糙度和扭曲 |
| 下雨 | 数量、范围、高度、雨线长度和宽度、下落速度、倾斜和风向、长度变化、随机种子和颜色 |
| 光影 | 三点区域灯的目标、主灯强度、补光和轮廓光比例、位置、旋转、尺寸，各灯颜色以及补光和轮廓光开关 |
| 树林 | 散布数量、随机种子、针叶树或阔叶树、树高、树干和树冠尺寸、层数、缩放范围、坡度、高度范围、贴合表面和颜色 |
| 草地 | 散布数量、随机种子、草高、草宽、弯曲、叶片数、缩放范围、坡度、高度范围、贴合表面和颜色 |

树有分层针叶和低多边形阔叶两种造型，草是交叉叶片。雨通过几何节点持续循环下落；风向和倾斜改变雨线方向。生成后可以继续编辑对象、材质和节点。

## 安装

需要 Blender 4.2 或更新版本；目前已在 Steam 版 Blender 5.3.1 测试，其他版本尚未逐一验证。

1. 从源码自行打包插件 ZIP（见下方）；发布版本可在 [Releases](https://github.com/ra1nyxin/ra1nyxinMenuBlender/releases) 中获取。
2. 在 Blender 中打开 **编辑 > 偏好设置 > 插件**，通过右上角菜单选择 **从磁盘安装**，选中 ZIP。
3. 启用 **ra1nyxinMenu**。进入 3D 视图，按 `N` 展开侧栏，打开 **ra1nyxin** 标签。

## 使用

1. 在侧栏顶部选择生成器，调整参数，点击生成按钮。参数属于当前场景，会随 blend 文件保存；修改参数后再次点击会新建结果，不会自动修改上一次的结果。
2. 生成树林或草地之前，先在对象模式下选中一个网格表面，例如刚生成的地面。散布从表面上方垂直投射，参数中的最大坡度会过滤过陡的位置。如果表面有空洞、过陡或不在高度范围内，实际数量可能少于请求数量。高度范围按世界坐标计算，勾选贴合表面后植被会沿表面法线生长。
3. 新对象放在各自的 `ra1nyxin | …` 集合中；树和草共享网格数据，方便管理。选择生成的对象可继续调整变换，编辑共享网格会影响同一批中的实例。

天空会把当前场景的 World 切换成新建的天空 World，原有 World 数据仍留在文件中。雾使用体积材质，实际观感和渲染器、光照有关；雨线为简单网格，适合远景或配合运动模糊使用。生成操作支持 Blender 撤销。

## 从源码打包

在仓库根目录执行：

```powershell
Compress-Archive -Path ra1nyxinMenu -DestinationPath ra1nyxinMenu.zip -Force
```

ZIP 根目录应包含 `ra1nyxinMenu/__init__.py`，然后按上面的方式安装。

## 开发测试

使用本机 Blender 执行后台冒烟测试：

```powershell
& "D:\Steam\steamapps\common\Blender\blender.exe" -b --factory-startup --python-exit-code 1 --python tests\smoke.py
```

测试会切换到简体中文界面，注册插件、运行七个生成器、检查关键参数和动画，再注销插件。也可以将命令中的 Blender 路径换成自己的安装路径。

## 许可证

[MIT License](LICENSE) · 作者 [ra1nyxin](https://github.com/ra1nyxin)

