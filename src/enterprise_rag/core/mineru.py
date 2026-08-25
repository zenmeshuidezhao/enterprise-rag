import shutil
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse

import aiofiles
import httpx

from enterprise_rag.core.config import get_settings
from enterprise_rag.core.log import logger

# 轮询默认配置
_POLL_MAX_TIMES = 100
_POLL_INTERVAL = 3


class MinerUClient:
    """MinerU API client for document parsing."""

    def __init__(self) -> None:
        settings = get_settings()
        self._base_url = settings.mineru_api_base
        self._api_key = settings.mineru_api_key
        self._headers: dict[str, str] = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }
        self._client = httpx.AsyncClient(
            headers=self._headers, timeout=30
        )

    async def upload_file(self, file_path: Path) -> str | None:
        """Upload a file to MinerU and poll until parsing is done.

        Returns the full_zip_url on success, None on timeout.
        """
        batch_id = await self._create_batch(file_path)
        await self._upload_to_s3(file_path, batch_id)
        return await self._poll_result(batch_id)

    async def _create_batch(self, file_path: Path) -> str:
        """Create a parsing batch and return the batch_id."""
        url = f"{self._base_url}/file-urls/batch"
        data = {"files": [{"name": file_path.name}]}

        response = await self._client.post(url, json=data)
        response.raise_for_status()

        response_json = response.json()
        file_url: str = response_json["data"]["file_urls"][0]
        batch_id: str = response_json["data"]["batch_id"]

        # 暂存 file_url 供 _upload_to_s3 使用
        self._pending_upload_url = file_url
        return batch_id

    async def _upload_to_s3(self, file_path: Path, batch_id: str) -> None:
        """Upload file content to the S3 presigned URL."""
        async with aiofiles.open(file_path, "rb") as fp:
            file_content = await fp.read()

        async with httpx.AsyncClient(timeout=60) as upload_client:
            upload_response = await upload_client.put(
                self._pending_upload_url,
                content=file_content,
            )
        upload_response.raise_for_status()
        logger.debug(f"{batch_id} uploaded {file_path.name}")

    async def _poll_result(self, batch_id: str) -> str | None:
        """Poll MinerU for parsing result until done or timeout."""
        poll_url = f"{self._base_url}/extract-results/batch/{batch_id}"
        polled_times = 0

        while polled_times < _POLL_MAX_TIMES:
            await asyncio.sleep(_POLL_INTERVAL)

            poll_response = await self._client.get(poll_url, timeout=10)
            poll_response.raise_for_status()

            poll_data = poll_response.json()
            extract_result = poll_data["data"]["extract_result"]

            if not extract_result:
                polled_times += 1
                continue

            result_item = extract_result[0]
            state = result_item["state"]

            if state == "done":
                full_zip_url = result_item.get("full_zip_url")
                if isinstance(full_zip_url, str):
                    return full_zip_url
            elif state == "failed":
                error = result_item.get("err_msg", "MinerU parse failed")
                raise RuntimeError(f"{batch_id} failed: {error}")
            else:
                logger.debug(
                    f"{batch_id} poll #{polled_times + 1}, state: {state}"
                )

            polled_times += 1

        logger.info(f"{batch_id} poll timeout")
        return None

    async def download_markdown(
        self, full_zip_url: str, output_dir: Path
    ) -> Path | None:
        """Download ZIP from MinerU, extract and return the markdown file path."""
        pdf_stem = output_dir.name
        zip_filename = (
            Path(unquote(urlparse(full_zip_url).path)).name
            or f"{pdf_stem}_result.zip"
        )

        # 1. 下载 ZIP（用干净 client，不带 auth 头，兼容 S3 预签名 URL）
        logger.info(f"开始下载 MinerU 解析结果 ZIP 包: {full_zip_url}")
        async with httpx.AsyncClient(timeout=120) as download_client:
            response = await download_client.get(full_zip_url)
        response.raise_for_status()

        # 2. 准备输出目录
        if output_dir.exists():
            await asyncio.to_thread(shutil.rmtree, output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # 3. 写入 ZIP 并解压
        zip_save_path = output_dir / zip_filename
        try:
            async with aiofiles.open(zip_save_path, mode="wb") as fp:
                await fp.write(response.content)
            logger.info(f"ZIP 包下载完成: {zip_save_path}")

            await asyncio.to_thread(self._extract_zip, zip_save_path, output_dir)
        finally:
            if zip_save_path.exists():
                await asyncio.to_thread(zip_save_path.unlink)

        logger.info(f"ZIP 包解压完成: {output_dir}")

        # 4. 找到目标 Markdown 文件
        return self._find_markdown(output_dir, pdf_stem)

    @staticmethod
    def _extract_zip(zip_path: Path, output_dir: Path) -> None:
        """Extract ZIP safely, blocking path traversal attacks."""
        resolved_output = output_dir.resolve()
        with zipfile.ZipFile(zip_path, "r") as zf:
            for info in zf.infolist():
                member_path = (resolved_output / info.filename).resolve()
                if (
                    member_path != resolved_output
                    and resolved_output not in member_path.parents
                ):
                    raise RuntimeError(
                        f"ZIP 包中包含非法路径: {info.filename}"
                    )
            zf.extractall(output_dir)

    @staticmethod
    def _find_markdown(output_dir: Path, pdf_stem: str) -> Path:
        """Find the best matching markdown file in output_dir."""
        md_files = list(output_dir.rglob("*.md"))
        if not md_files:
            raise FileNotFoundError(f"未找到 Markdown 文件: {output_dir}")

        # 优先匹配同名
        for md_file in md_files:
            if md_file.stem == pdf_stem:
                return md_file

        # 其次匹配 full.md
        for md_file in md_files:
            if md_file.name.lower() == "full.md":
                break
        else:
            md_file = md_files[0]

        # 重命名为 PDF 同名
        if md_file.stem != pdf_stem:
            new_path = md_file.with_name(f"{pdf_stem}.md")
            try:
                md_file.rename(new_path)
                md_file = new_path
            except OSError as exc:
                logger.warning(f"Markdown 文件重命名失败，继续使用原文件: {exc}")

        return md_file


if __name__ == "__main__":
    import asyncio

    async def main() -> None:
        client = MinerUClient()
        test_file = Path("tests/test.pdf")
        if test_file.exists():
            result = await client.upload_file(test_file)
            print(f"Upload result: {result}")

            if result:
                md_path = await client.download_markdown(
                    result, Path("temp_files")
                )
                print(f"Markdown: {md_path}")
        else:
            print(f"Test file not found: {test_file.resolve()}")

    asyncio.run(main())
