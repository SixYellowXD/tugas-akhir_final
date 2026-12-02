import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';

import '../models/analysis_result.dart';

class DocumentAnalysisService {
  static const String baseUrl = 'http://127.0.0.1:8000';

  /// Batas waktu satu permintaan analisis (unggah + inferensi + respons).
  static const Duration requestTimeout = Duration(seconds: 30);

  static const String _pesanTidakTerhubung =
      'Tidak dapat terhubung ke server DocuGuard. '
      'Pastikan server aktif dan perangkat terhubung ke jaringan, lalu coba lagi.';

  MediaType _getMediaType(String filePath) {
    final String lowerPath = filePath.toLowerCase();

    if (lowerPath.endsWith('.png')) {
      return MediaType('image', 'png');
    }

    if (lowerPath.endsWith('.jpg') || lowerPath.endsWith('.jpeg')) {
      return MediaType('image', 'jpeg');
    }

    throw Exception(
      'Format gambar tidak didukung. '
      'Gunakan JPG, JPEG, atau PNG.',
    );
  }

  /// Mengirim permintaan dengan batas waktu; galat jaringan diubah
  /// menjadi pesan yang mudah dipahami pengguna.
  Future<http.Response> _send(http.MultipartRequest request) async {
    final http.Client client = http.Client();

    try {
      final http.StreamedResponse streamedResponse = await client
          .send(request)
          .timeout(requestTimeout);

      return await http.Response.fromStream(
        streamedResponse,
      ).timeout(requestTimeout);
    } on TimeoutException {
      throw Exception(
        'Server tidak merespons dalam ${requestTimeout.inSeconds} detik. '
        'Periksa koneksi lalu coba lagi.',
      );
    } on SocketException {
      throw Exception(_pesanTidakTerhubung);
    } on http.ClientException {
      throw Exception(_pesanTidakTerhubung);
    } finally {
      client.close();
    }
  }

  Future<AnalysisResult> analyzeDocument(File imageFile) async {
    final Uri uri = Uri.parse('$baseUrl/analyze');

    final http.MultipartRequest request = http.MultipartRequest('POST', uri);

    final MediaType mediaType = _getMediaType(imageFile.path);

    request.files.add(
      await http.MultipartFile.fromPath(
        'file',
        imageFile.path,
        contentType: mediaType,
      ),
    );

    final http.Response response = await _send(request);

    print('DocuGuard response (${response.statusCode}): ${response.body}');

    Map<String, dynamic>? body;

    try {
      final dynamic decoded = jsonDecode(response.body);

      if (decoded is Map<String, dynamic>) {
        body = decoded;
      }
    } catch (_) {
      body = null;
    }

    if (response.statusCode >= 500) {
      throw Exception(
        'Terjadi kesalahan pada server (HTTP ${response.statusCode}). '
        'Coba lagi beberapa saat.',
      );
    }

    if (response.statusCode != 200) {
      final String message =
          body?['detail']?.toString() ??
          'Analisis dokumen gagal (HTTP ${response.statusCode}).';

      throw Exception(message);
    }

    if (body == null) {
      throw Exception('Respons server tidak valid.');
    }

    return AnalysisResult.fromJson(body);
  }
}
