import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'processing_screen.dart';

class UploadScreen extends StatefulWidget {
  const UploadScreen({super.key});

  @override
  State<UploadScreen> createState() => _UploadScreenState();
}

class _UploadScreenState extends State<UploadScreen> {
  File? _selectedImage;
  final ImagePicker _picker = ImagePicker();
  String _errorMessage = '';

  Future<void> _pickImage() async {
    setState(() {
      _errorMessage = '';
    });
    
    final XFile? pickedFile = await _picker.pickImage(source: ImageSource.gallery);
    
    if (pickedFile != null) {
      final file = File(pickedFile.path);
      
      // Validasi ekstensi
      final ext = pickedFile.path.split('.').last.toLowerCase();
      if (!['jpg', 'jpeg', 'png'].contains(ext)) {
        setState(() {
          _errorMessage = 'Format file tidak didukung. Harap unggah JPG, JPEG, atau PNG.';
          _selectedImage = null;
        });
        return;
      }

      // Validasi ukuran (max 10MB)
      final int sizeInBytes = await file.length();
      if (sizeInBytes > 10 * 1024 * 1024) {
        setState(() {
          _errorMessage = 'Ukuran file terlalu besar. Maksimal 10MB.';
          _selectedImage = null;
        });
        return;
      }

      setState(() {
        _selectedImage = file;
      });
    }
  }

  void _analyzeDocument() {
    if (_selectedImage == null) return;
    
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (context) => ProcessingScreen(imageFile: _selectedImage!),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Unggah Dokumen'),
      ),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24.0),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              if (_selectedImage != null) ...[
                Image.file(
                  _selectedImage!,
                  height: 300,
                  fit: BoxFit.contain,
                ),
                const SizedBox(height: 24),
              ] else ...[
                Container(
                  height: 200,
                  width: double.infinity,
                  decoration: BoxDecoration(
                    color: Colors.grey[200],
                    border: Border.all(color: Colors.grey, style: BorderStyle.solid),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: const Center(
                    child: Text('Belum ada gambar yang dipilih.'),
                  ),
                ),
                const SizedBox(height: 24),
              ],
              
              if (_errorMessage.isNotEmpty) ...[
                Text(
                  _errorMessage,
                  style: const TextStyle(color: Colors.red),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 16),
              ],

              Row(
                mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                children: [
                  ElevatedButton.icon(
                    onPressed: _pickImage,
                    icon: const Icon(Icons.image),
                    label: const Text('Pilih Gambar'),
                  ),
                  if (_selectedImage != null)
                    ElevatedButton.icon(
                      onPressed: _analyzeDocument,
                      icon: const Icon(Icons.analytics),
                      label: const Text('Analisis'),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: Colors.blue,
                        foregroundColor: Colors.white,
                      ),
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
