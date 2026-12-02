import 'package:flutter/material.dart';
import 'screens/home_screen.dart';

void main() {
  runApp(const DocuGuardApp());
}

class DocuGuardApp extends StatelessWidget {
  const DocuGuardApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'DocuGuard AI',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.blue),
        useMaterial3: true,
      ),
      home: const HomeScreen(),
      debugShowCheckedModeBanner: false,
    );
  }
}
