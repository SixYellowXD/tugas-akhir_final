class AnalysisResult {
  final String prediction;
  final String className;
  final double authenticProbability;
  final double forgedProbability;
  final double confidenceScore;
  final double threshold;

  const AnalysisResult({
    required this.prediction,
    required this.className,
    required this.authenticProbability,
    required this.forgedProbability,
    required this.confidenceScore,
    required this.threshold,
  });

  factory AnalysisResult.fromJson(Map<String, dynamic> json) {
    return AnalysisResult(
      prediction: json['prediction']?.toString() ?? 'Tidak Diketahui',

      className: json['class_name']?.toString() ?? 'unknown',

      authenticProbability:
          (json['authentic_probability'] as num?)?.toDouble() ?? 0.0,

      forgedProbability:
          (json['forged_probability'] as num?)?.toDouble() ?? 0.0,

      confidenceScore: (json['confidence_score'] as num?)?.toDouble() ?? 0.0,

      threshold: (json['threshold'] as num?)?.toDouble() ?? 41.5,
    );
  }
}
