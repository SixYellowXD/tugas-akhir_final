import 'dart:io';

import 'package:flutter/material.dart';

import '../models/analysis_result.dart';
import '../services/document_analysis_service.dart';
import 'result_screen.dart';

class ProcessingScreen extends StatefulWidget {
  final File imageFile;

  const ProcessingScreen({super.key, required this.imageFile});

  @override
  State<ProcessingScreen> createState() {
    return _ProcessingScreenState();
  }
}

class _ProcessingScreenState extends State<ProcessingScreen> {
  final DocumentAnalysisService _analysisService = DocumentAnalysisService();

  String _statusText = 'Mengunggah dokumen...';
  String? _errorMessage;
  bool _isProcessing = false;

  @override
  void initState() {
    super.initState();

    WidgetsBinding.instance.addPostFrameCallback((_) {
      _startProcessing();
    });
  }

  Future<void> _startProcessing() async {
    if (_isProcessing) {
      return;
    }

    setState(() {
      _isProcessing = true;
      _errorMessage = null;
      _statusText = 'Mengunggah dokumen...';
    });

    try {
      await Future<void>.delayed(const Duration(milliseconds: 500));

      if (!mounted) {
        return;
      }

      setState(() {
        _statusText = 'Mengekstrak fitur visual dan noise...';
      });

      final AnalysisResult result = await _analysisService.analyzeDocument(
        widget.imageFile,
      );

      if (!mounted) {
        return;
      }

      setState(() {
        _statusText = 'Analisis selesai...';
      });

      Navigator.pushReplacement(
        context,
        MaterialPageRoute(
          builder: (_) =>
              ResultScreen(imageFile: widget.imageFile, result: result),
        ),
      );
    } catch (error) {
      if (!mounted) {
        return;
      }

      setState(() {
        _errorMessage = error.toString().replaceFirst('Exception: ', '');

        _statusText = 'Analisis gagal';
      });
    } finally {
      if (mounted) {
        setState(() {
          _isProcessing = false;
        });
      }
    }
  }

  Future<void> _retryProcessing() async {
    await _startProcessing();
  }

  void _returnToUpload() {
    Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    final bool hasError = _errorMessage != null;

    return Scaffold(
      appBar: AppBar(title: const Text('Memproses Dokumen')),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: hasError ? _buildErrorContent() : _buildProcessingContent(),
        ),
      ),
    );
  }

  Widget _buildProcessingContent() {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        const CircularProgressIndicator(),
        const SizedBox(height: 24),
        Text(
          _statusText,
          textAlign: TextAlign.center,
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 12),
        const Text(
          'Model sedang menganalisis dokumen.',
          textAlign: TextAlign.center,
        ),
      ],
    );
  }

  Widget _buildErrorContent() {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        const Icon(Icons.error_outline, size: 64, color: Colors.red),
        const SizedBox(height: 16),
        const Text(
          'Analisis Gagal',
          style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 12),
        Text(
          _errorMessage ?? 'Terjadi kesalahan.',
          textAlign: TextAlign.center,
        ),
        const SizedBox(height: 24),
        ElevatedButton(
          onPressed: _isProcessing ? null : _retryProcessing,
          child: const Text('Coba Lagi'),
        ),
        const SizedBox(height: 12),
        TextButton(onPressed: _returnToUpload, child: const Text('Kembali')),
      ],
    );
  }
}
