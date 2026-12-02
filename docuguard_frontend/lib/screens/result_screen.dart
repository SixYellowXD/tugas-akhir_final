import 'dart:io';

import 'package:flutter/material.dart';

import '../models/analysis_result.dart';

class ResultScreen extends StatelessWidget {
  final File imageFile;
  final AnalysisResult result;

  const ResultScreen({
    super.key,
    required this.imageFile,
    required this.result,
  });

  @override
  Widget build(BuildContext context) {
    final bool isForged = result.className.toLowerCase() == 'forged';

    final Color statusColor = isForged ? Colors.red : Colors.green;

    final Color cardColor = isForged
        ? Colors.red.shade50
        : Colors.green.shade50;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Hasil Analisis'),
        automaticallyImplyLeading: false,
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(16),
              child: Image.file(imageFile, height: 250, fit: BoxFit.contain),
            ),

            const SizedBox(height: 24),

            Card(
              elevation: 4,
              color: cardColor,
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  children: [
                    Icon(
                      isForged
                          ? Icons.warning_amber_rounded
                          : Icons.verified_outlined,
                      size: 56,
                      color: statusColor,
                    ),

                    const SizedBox(height: 12),

                    Text(
                      result.prediction,
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: 24,
                        fontWeight: FontWeight.bold,
                        color: statusColor,
                      ),
                    ),

                    const SizedBox(height: 8),

                    Text(
                      'Skor Prediksi: '
                      '${result.confidenceScore.toStringAsFixed(2)}%',
                      style: const TextStyle(fontSize: 18),
                    ),
                  ],
                ),
              ),
            ),

            const SizedBox(height: 24),

            _buildProbabilityCard(),

            const SizedBox(height: 24),

            const Card(
              child: Padding(
                padding: EdgeInsets.all(16),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(Icons.info_outline, color: Colors.blue),
                    SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        'Hasil merupakan indikasi awal. '
                        'Verifikasi manual tetap diperlukan.',
                      ),
                    ),
                  ],
                ),
              ),
            ),

            const SizedBox(height: 24),

            ElevatedButton(
              onPressed: () {
                Navigator.popUntil(context, (route) => route.isFirst);
              },
              style: ElevatedButton.styleFrom(
                padding: const EdgeInsets.symmetric(vertical: 16),
                textStyle: const TextStyle(fontSize: 18),
              ),
              child: const Text('Deteksi Dokumen Lain'),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildProbabilityCard() {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Detail Probabilitas',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),

            const SizedBox(height: 20),

            _buildProbabilityItem(
              label: 'Probabilitas Asli',
              value: result.authenticProbability,
            ),

            const SizedBox(height: 16),

            _buildProbabilityItem(
              label: 'Probabilitas Palsu',
              value: result.forgedProbability,
            ),

            const Divider(height: 32),

            Text(
              'Threshold klasifikasi: '
              '${result.threshold.toStringAsFixed(2)}%',
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildProbabilityItem({required String label, required double value}) {
    final double progress = (value / 100).clamp(0.0, 1.0);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(label),
            Text(
              '${value.toStringAsFixed(2)}%',
              style: const TextStyle(fontWeight: FontWeight.bold),
            ),
          ],
        ),

        const SizedBox(height: 8),

        LinearProgressIndicator(
          value: progress,
          minHeight: 8,
          borderRadius: BorderRadius.circular(8),
        ),
      ],
    );
  }
}
