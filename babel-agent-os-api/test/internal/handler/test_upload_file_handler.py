from unittest.mock import Mock, patch

from pkg.response import HttpCode


class TestUploadFilePreview:
    @patch("internal.handler.upload_file_handler.socket.getaddrinfo")
    @patch("internal.handler.upload_file_handler.requests.get")
    def test_relays_external_files_for_authenticated_preview(self, mock_get, mock_getaddrinfo, client):
        mock_getaddrinfo.return_value = [(None, None, None, None, ("93.184.216.34", 443))]
        upstream = Mock(
            status_code=200,
            headers={"Content-Type": "application/pdf", "Content-Length": "4"},
        )
        upstream.iter_content.return_value = [b"%PDF"]
        mock_get.return_value = upstream

        response = client.get(
            "/upload-files/preview",
            query_string={"url": "https://example.com/example.pdf"},
            headers={"Range": "bytes=0-3"},
        )

        assert response.status_code == 200
        assert response.content_type == "application/pdf"
        assert response.data == b"%PDF"
        assert mock_get.call_args.kwargs["headers"]["Range"] == "bytes=0-3"

    def test_rejects_private_network_urls(self, client):
        response = client.get(
            "/upload-files/preview",
            query_string={"url": "http://127.0.0.1/private.pdf"},
        )

        assert response.is_json
        assert response.get_json()["code"] == HttpCode.FAIL
