# 依赖、初始化与数据源配置

保留普通 Skill 结构，不提供独立应用。Python 3.11–3.13，核心直接依赖仅 NumPy、Matplotlib。
版本见 requirements.txt；Matplotlib 的传递依赖由 pip 解析安装，不是完整传递依赖锁文件。
运行验证基线为 macOS + CPython 3.13，Windows/Linux 尚未执行全流程测试。

## Agent 环境流程

优先使用宿主支持的环境准备能力，检查依赖、隔离安装，仅在 ready 后使用其返回的
Python 绝对路径运行。若不支持本地 Skill，使用标准库入口：

```bash
python3 scripts/setup_env.py --check
python3 scripts/setup_env.py --run poster.py --city 杭州 --preview
```

Windows 可将 `python3` 换为 `py -3.13`。默认解释器版本不合适时，先寻找已有兼容版本。
入口会实际测试 Agg 画布，复用版本完全匹配的环境，否则在 `~/.cache/map-poster-env/`
新建独立环境。支持 `--cache-dir` / `MAP_POSTER_ENV_CACHE`、`--index-url`、`--wheel-dir`。
只接受二进制 wheel，不源码编译，不改全局环境，不静默切换第三方镜像。
首次下载仍可能受网络影响；安装失败停止运行，不要求用户逐个排包。

Brotli/Zstd 为可选压缩扩展，不随核心默认安装。遇到相应归档会明确报错，
由 Agent 根据发行包 `Brotli` / `zstandard` 核对兼容版本后安装到实际运行的隔离环境，
或换成 gzip/无压缩的兼容归档。不要直接安装到系统 Python。

## 数据源地址配置

设置 `MAP_POSTER_SOURCES` 为 JSON 文件绝对路径，只覆盖地址，不改变解析 schema：

```json
{
  "pmtiles": {
    "pmtiles_url": "https://your-host.example/basemap.pmtiles",
    "pmtiles_urls": []
  },
  "versatiles": {
    "template": "https://your-host.example/tiles/{z}/{x}/{y}"
  }
}
```

以上地址仅为格式示例，不是可用服务。归档必须为 PMTiles v3、MVT、Protomaps schema；
versatiles 必须为 Shortbread，openfreemap 必须为 OpenMapTiles。服务需支持正确的
HTTP Range 206 响应，不得把普通文件服务器当 Range 源。覆盖主归档后默认清空原备用源。
不要在配置中写入密钥/令牌，也不要把含敏感信息的 URL 用作数据源。

已有默认地址仍保留，但不承诺长期可用。地址变化会隔离瓦片缓存，避免混入旧数据。
`--no-cache` 同样适用于 PMTiles；PMTiles 元数据头目前仍需联网读取，不是完整离线模式。
部分下载失败会警告地图可能不完整；全部下载失败、缺少解压包会明确停止，不当作空瓦片。
