import 'package:flutter/material.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'dart:async';
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:web_socket_channel/web_socket_channel.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import '../../theme/colors.dart';
import '../../config/app_config.dart';
import '../login_screen.dart';
import 'package:camera/camera.dart';

class CashierDashboard extends StatefulWidget {
  final String fullName;
  const CashierDashboard({super.key, required this.fullName});

  @override
  State<CashierDashboard> createState() => _CashierDashboardState();
}

class _CashierDashboardState extends State<CashierDashboard>
    with WidgetsBindingObserver {
  final List<Map<String, dynamic>> _cartItems = [];
  bool _isDetecting = false;
  bool _ignoreWsDetection = false;
  String _statusMessage = 'Ready — Place products in front of camera';
  Color _statusColor = const Color(0xFF6B7280);
  final String _apiBase = AppConfig.apiBase;
  final String _weightBase = AppConfig.weightBase;

  // Camera
  CameraController? _cameraController;
  List<CameraDescription>? _cameras;
  bool _cameraInitialized = false;
  bool _cameraFailed = false;

  // WebSocket
  WebSocketChannel? _wsChannel;

  // Weight scale
  Timer? _weightTimer;

  double get _cartTotal =>
      _cartItems.fold(0, (sum, item) => sum + (item['total'] as double));

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    if (!kIsWeb) _initCamera();
    _connectWebSocket();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    for (final item in _cartItems) {
      (item['weight_controller'] as TextEditingController?)?.dispose();
    }
    _weightTimer?.cancel();
    _cameraController?.dispose();
    _wsChannel?.sink.close();
    super.dispose();
  }

  void _clearCart() {
    for (final item in _cartItems) {
      (item['weight_controller'] as TextEditingController?)?.dispose();
    }
    _cartItems.clear();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (kIsWeb) return;
    if (state == AppLifecycleState.inactive ||
        state == AppLifecycleState.paused) {
      // Keep the camera running — a brief app switch, dimmed screen, or
      // notification should not interrupt live detection. Only a fully
      // killed app (detached) releases the camera.
      return;
    } else if (state == AppLifecycleState.resumed) {
      _resumeCamera();
    } else if (state == AppLifecycleState.detached) {
      _cameraController?.dispose();
      _cameraController = null;
      if (mounted) setState(() => _cameraInitialized = false);
    }
  }

  Future<void> _resumeCamera() async {
    if (kIsWeb) return;
    try {
      if (_cameraController != null && _cameraInitialized) {
        await _cameraController!.resumePreview();
      } else {
        await _initCamera();
      }
    } catch (_) {
      await _cameraController?.dispose();
      _cameraController = null;
      if (mounted) setState(() => _cameraInitialized = false);
      await _initCamera();
    }
  }

  void _connectWebSocket() {
    try {
      final wsUrl = _apiBase.replaceFirst('https://', 'wss://').replaceFirst('http://', 'ws://');
      _wsChannel = WebSocketChannel.connect(Uri.parse('$wsUrl/ws'));
      _wsChannel!.stream.listen((msg) {
        final data = json.decode(msg as String);
        if (data['type'] == 'products_detected' && !_ignoreWsDetection) {
          final products = List<Map<String, dynamic>>.from(data['products']);
          if (mounted) _handleDetectedProducts(products);
        } else if (data['type'] == 'cart_update') {
          if (mounted) {
            _syncCartFromMessage(List<dynamic>.from(data['cart'] ?? []));
          }
        } else if (data['type'] == 'cart_clear') {
          if (mounted) setState(_clearCart);
        }
      }, onError: (error) {
        print('WebSocket error: $error');
        Future.delayed(const Duration(seconds: 3), _connectWebSocket);
      }, onDone: () {
        Future.delayed(const Duration(seconds: 3), _connectWebSocket);
      });
    } catch (_) {}
  }

  // Tells every other connected device to clear its cart too.
  void _broadcastCartClear() {
    _wsChannel?.sink.add(json.encode({'type': 'cart_clear'}));
  }

  // Sends this device's current cart to every other connected device.
  void _broadcastCartUpdate() {
    _wsChannel?.sink.add(json.encode({
      'type': 'cart_update',
      'cart': _cartItems
          .map((item) => {
                'name': item['name'],
                'brand': item['brand'],
                'price': item['price'],
                'is_weight': item['is_weight'],
                'weight_kg': item['weight_kg'],
                'total': item['total'],
                'product_id': item['product_id'],
                'quantity': item['quantity'] ?? 1,
                'category': item['category'],
                'price_per_dozen': item['price_per_dozen'],
              })
          .toList(),
    }));
  }

  // Applies another device's cart to this one. Reuses existing weight
  // controllers (matched by product_id+name) instead of recreating every
  // TextEditingController on every sync — otherwise a cart update for one
  // item would blow away the focus/cursor of a weight field the local
  // cashier is actively typing into for an unrelated item.
  void _syncCartFromMessage(List<dynamic> cartData) {
    final existingControllers = <String, TextEditingController>{};
    for (final item in _cartItems) {
      final ctrl = item['weight_controller'] as TextEditingController?;
      if (ctrl != null) {
        existingControllers['${item['product_id']}_${item['name']}'] = ctrl;
      }
    }

    final newItems = <Map<String, dynamic>>[];
    for (final item in cartData) {
      final isWeight = item['is_weight'] ?? false;
      final weightKg = (item['weight_kg'] ?? 0).toDouble();
      final key = '${item['product_id']}_${item['name']}';
      TextEditingController? ctrl;
      if (isWeight) {
        ctrl = existingControllers.remove(key) ?? TextEditingController();
        final text = weightKg > 0 ? weightKg.toString() : '';
        if (ctrl.text != text) ctrl.text = text;
      }
      newItems.add({
        'name': item['name'],
        'brand': item['brand'] ?? '',
        'price': (item['price'] ?? 0).toDouble(),
        'is_weight': isWeight,
        'weight_kg': weightKg,
        'weight_controller': ctrl,
        'total': (item['total'] ?? 0).toDouble(),
        'product_id': item['product_id'],
        'quantity': item['quantity'] ?? 1,
        'category': item['category'],
        'price_per_dozen': (item['price_per_dozen'] as num?)?.toDouble(),
      });
    }

    // Leftover controllers belong to items no longer in the synced cart.
    for (final ctrl in existingControllers.values) {
      ctrl.dispose();
    }

    setState(() {
      _cartItems
        ..clear()
        ..addAll(newItems);
    });
  }

  Future<void> _initCamera() async {
    try {
      _cameras = await availableCameras();
      if (_cameras != null && _cameras!.isNotEmpty) {
        final backCamera = _cameras!.firstWhere(
          (cam) => cam.lensDirection == CameraLensDirection.back,
          orElse: () => _cameras![0],
        );
        _cameraController = CameraController(
          backCamera,
          ResolutionPreset.max,
          enableAudio: false,
        );
        await _cameraController!.initialize();
        if (mounted) {
          setState(() {
            _cameraInitialized = true;
            _cameraFailed = false;
          });
        }
      }
    } catch (e) {
      print('Camera error: $e');
      if (mounted) setState(() => _cameraFailed = true);
    }
  }

  // ── Capture & Detect ──────────────────────────────────────────────────────
  Future<void> _captureAndDetect() async {
    setState(() {
      _isDetecting = true;
      _statusMessage = '🔍 Detecting products...';
      _statusColor = const Color(0xFFF9A602);
    });

    // Set BEFORE the request goes out. The backend's /detect handler
    // broadcasts this same detection over WebSocket to every connected
    // device — including this one — and that broadcast can land before
    // this device's own HTTP response does. Setting the flag only after
    // awaiting the response left a race where both the WebSocket echo
    // and the HTTP response each added the same detected products to the
    // cart, causing duplicates (e.g. a detected item appearing twice).
    _ignoreWsDetection = true;

    try {
      if (_cameraInitialized && _cameraController != null) {
        // Real camera capture
        final image = await _cameraController!.takePicture();
        final imageBytes = await image.readAsBytes();

        final request = http.MultipartRequest(
          'POST',
          Uri.parse('$_apiBase/detect'),
        );
        request.files.add(http.MultipartFile.fromBytes(
          'file',
          imageBytes,
          filename: 'capture.jpg',
        ));

        final response = await request.send();
        final responseBody = await response.stream.bytesToString();
        final data = json.decode(responseBody);

        if (data['products'] != null) {
          final products = List<Map<String, dynamic>>.from(data['products']);
          _handleDetectedProducts(products);
        } else {
          setState(() {
            _statusMessage = '⚠️ No products detected!';
            _statusColor = AppColors.gold;
          });
        }
      } else {
        // Mock detection — camera not available
        await Future.delayed(const Duration(seconds: 1));
        _showMockDetectionResult();
      }
    } catch (e) {
      setState(() {
        _statusMessage = '❌ Detection failed!';
        _statusColor = const Color(0xFFDC2626);
      });
      _showErrorSnack('Server unreachable — check your internet connection');
    } finally {
      setState(() => _isDetecting = false);
      Future.delayed(const Duration(seconds: 5), () {
        _ignoreWsDetection = false;
      });
    }
  }

  void _showErrorSnack(String msg) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Row(
        children: [
          const Icon(Icons.wifi_off, color: Colors.white, size: 18),
          const SizedBox(width: 10),
          Expanded(child: Text(msg, style: const TextStyle(color: Colors.white))),
        ],
      ),
      backgroundColor: const Color(0xFFDC2626),
      behavior: SnackBarBehavior.floating,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      duration: const Duration(seconds: 4),
      action: SnackBarAction(
        label: 'Dismiss',
        textColor: Colors.white70,
        onPressed: () => ScaffoldMessenger.of(context).hideCurrentSnackBar(),
      ),
    ));
  }

  void _showMockDetectionResult() {
    final mockProducts = [
      {
        'name': 'CocoMo',
        'brand': 'LU',
        'weight_based': false,
        'price_per_unit': 20.0,
        'price_per_kg': 0.0,
        'status': 'ready',
        'id': 3,
      },
      {
        'name': 'Tomato',
        'brand': 'Local',
        'weight_based': true,
        'price_per_unit': 0.0,
        'price_per_kg': 100.0,
        'status': 'weight_required',
        'id': 48,
      },
      {
        'name': 'Lays French Cheese',
        'brand': 'Lays',
        'weight_based': false,
        'price_per_unit': 20.0,
        'price_per_kg': 0.0,
        'status': 'ready',
        'id': 4,
      },
    ];
    _handleDetectedProducts(mockProducts);
  }

  void _handleDetectedProducts(List<Map<String, dynamic>> products) {
    // Group by product name and add straight to cart — no popups
    final Map<String, Map<String, dynamic>> grouped = {};
    final Map<String, int> counts = {};
    for (final product in products) {
      final key = product['name'] as String;
      grouped.putIfAbsent(key, () => product);
      counts[key] = (counts[key] ?? 0) + 1;
    }

    for (final entry in grouped.entries) {
      final product = entry.value;
      final count = counts[entry.key]!;
      final isWeight = product['weight_based'] == true ||
          product['status'] == 'weight_required';
      if (isWeight) {
        _addToCart(
          name: product['name'],
          brand: product['brand'] ?? '',
          price: (product['price_per_kg'] ?? 0).toDouble(),
          isWeight: true,
          weightKg: 0,
          productId: product['id'],
          category: product['category'],
        );
      } else {
        for (int i = 0; i < count; i++) {
          _addToCart(
            name: product['name'],
            brand: product['brand'] ?? '',
            price: (product['price_per_unit'] ?? 0).toDouble(),
            isWeight: false,
            productId: product['id'],
            category: product['category'],
            priceDozen: (product['price_per_dozen'] as num?)?.toDouble(),
          );
        }
      }
    }

    setState(() {
      _statusMessage = '✅ ${grouped.length} product type(s) added to cart!';
      _statusColor = const Color(0xFF16A34A);
    });
  }

  void _addToCart({
    required String name,
    required String brand,
    required double price,
    required bool isWeight,
    double? weightKg,
    int? productId,
    String? category,
    double? priceDozen,
  }) {
    // Fixed-price items already in the cart just get their quantity bumped
    if (!isWeight) {
      final existingIndex = _cartItems.indexWhere(
          (item) => item['name'] == name && item['is_weight'] == false);
      if (existingIndex != -1) {
        _increaseQty(existingIndex);
        return;
      }
    } else {
      // A weight-based product already in the cart doesn't get a second
      // blank row on a re-scan/re-detect — one line per product, same as
      // fixed-price items above.
      final alreadyInCart = _cartItems
          .any((item) => item['name'] == name && item['is_weight'] == true);
      if (alreadyInCart) return;
    }

    final weightCtrl = isWeight
        ? TextEditingController(
            text:
                (weightKg != null && weightKg > 0) ? weightKg.toString() : '')
        : null;
    final total = isWeight ? (price * (weightKg ?? 0)) : price;

    setState(() {
      _cartItems.add({
        'name': name,
        'brand': brand,
        'price': price,
        'is_weight': isWeight,
        'weight_kg': weightKg ?? 0,
        'weight_controller': weightCtrl,
        'total': total,
        'product_id': productId,
        'quantity': 1,
        'category': category,
        'price_per_dozen': priceDozen,
      });
    });
    _broadcastCartUpdate();
  }

  void _increaseQty(int index) {
    setState(() {
      final qty = ((_cartItems[index]['quantity'] ?? 1) as int) + 1;
      _cartItems[index]['quantity'] = qty;
      _cartItems[index]['total'] = (_cartItems[index]['price'] as double) * qty;
    });
    _broadcastCartUpdate();
  }

  void _decreaseQty(int index) {
    setState(() {
      final currentQty = (_cartItems[index]['quantity'] ?? 1) as int;
      if (currentQty > 1) {
        _cartItems[index]['quantity'] = currentQty - 1;
        _cartItems[index]['total'] =
            (_cartItems[index]['price'] as double) * (currentQty - 1);
      } else {
        (_cartItems[index]['weight_controller'] as TextEditingController?)
            ?.dispose();
        _cartItems.removeAt(index);
      }
    });
    _broadcastCartUpdate();
  }

  void _removeItem(int index) {
    setState(() {
      (_cartItems[index]['weight_controller'] as TextEditingController?)
          ?.dispose();
      _cartItems.removeAt(index);
    });
    _broadcastCartUpdate();
  }

  void _updateWeight(int index, String value) {
    final kg = double.tryParse(value) ?? 0;
    setState(() {
      _cartItems[index]['weight_kg'] = kg;
      _cartItems[index]['total'] = (_cartItems[index]['price'] as double) * kg;
    });
    _broadcastCartUpdate();
  }

  Future<void> _readWeightForItem(int index) async {
    try {
      final res = await http
          .get(Uri.parse('$_weightBase/weight'))
          .timeout(const Duration(seconds: 4));
      final data = json.decode(res.body);
      final connected =
          data['scale_connected'] == true || data['connected'] == true;
      final rawKg = (data['weight_kg'] as num?)?.toDouble() ?? 0.0;
      // A resting/untared load cell often drifts slightly negative — that's
      // "nothing on the scale", not an error, so clamp it to zero.
      final kg = rawKg < 0 ? 0.0 : rawKg;
      if (!mounted) return;
      if (connected) {
        setState(() {
          _cartItems[index]['weight_kg'] = kg;
          _cartItems[index]['total'] =
              (_cartItems[index]['price'] as double) * kg;
          (_cartItems[index]['weight_controller'] as TextEditingController?)
              ?.text = kg.toStringAsFixed(3);
        });
        _broadcastCartUpdate();
        if (kg == 0) {
          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
            content:
                Text('Scale reads 0 kg — check the product is on the scale'),
          ));
        }
      } else {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
          content: Text('Scale not connected — enter weight manually'),
        ));
      }
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
        content: Text('Could not read scale'),
      ));
    }
  }


  // ── Manual Entry ──────────────────────────────────────────────────────────
  void _showManualEntry() {
    final nameCtrl = TextEditingController();
    final qtyCtrl = TextEditingController();
    Map<String, dynamic>? foundProduct;
    bool searching = false;
    String error = '';

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (context) => StatefulBuilder(
        builder: (context, setS) => Container(
          padding:
              EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
          decoration: const BoxDecoration(
            color: AppColors.white,
            borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
          ),
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Center(
                  child: Container(
                    width: 40,
                    height: 4,
                    decoration: BoxDecoration(
                        color: AppColors.border,
                        borderRadius: BorderRadius.circular(2)),
                  ),
                ),
                const SizedBox(height: 20),
                const Row(
                  children: [
                    Icon(Icons.edit_outlined,
                        color: AppColors.primary, size: 22),
                    SizedBox(width: 8),
                    Text('Manual Entry',
                        style: TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.bold,
                            color: AppColors.textPrimary)),
                  ],
                ),
                const SizedBox(height: 20),
                const Text('Product Name',
                    style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                        color: AppColors.textPrimary)),
                const SizedBox(height: 8),
                TextField(
                  controller: nameCtrl,
                  decoration: InputDecoration(
                    hintText: 'e.g. Tomato, CocoMo, Lays...',
                    hintStyle: const TextStyle(
                        color: AppColors.textSecondary, fontSize: 13),
                    prefixIcon: const Icon(Icons.search,
                        color: AppColors.primary, size: 20),
                    filled: true,
                    fillColor: AppColors.background,
                    border: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(12),
                        borderSide: BorderSide(
                            color: AppColors.border.withOpacity(0.3))),
                    focusedBorder: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(12),
                        borderSide: const BorderSide(
                            color: AppColors.primary, width: 2)),
                  ),
                  onChanged: (_) => setS(() {
                    foundProduct = null;
                    error = '';
                  }),
                ),
                const SizedBox(height: 12),
                const Text('Weight (kg/g) or Quantity',
                    style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                        color: AppColors.textPrimary)),
                const SizedBox(height: 8),
                TextField(
                  controller: qtyCtrl,
                  keyboardType:
                      const TextInputType.numberWithOptions(decimal: true),
                  decoration: InputDecoration(
                    hintText: 'e.g. 0.5 or 500g or 1',
                    hintStyle: const TextStyle(
                        color: AppColors.textSecondary, fontSize: 13),
                    prefixIcon: const Icon(Icons.scale_outlined,
                        color: AppColors.gold, size: 20),
                    filled: true,
                    fillColor: AppColors.background,
                    border: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(12),
                        borderSide: BorderSide(
                            color: AppColors.border.withOpacity(0.3))),
                    focusedBorder: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(12),
                        borderSide: const BorderSide(
                            color: AppColors.primary, width: 2)),
                  ),
                  onChanged: (_) => setS(() {}),
                ),
                if (foundProduct != null) ...[
                  const SizedBox(height: 14),
                  Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: AppColors.primary.withOpacity(0.05),
                      borderRadius: BorderRadius.circular(12),
                      border:
                          Border.all(color: AppColors.primary.withOpacity(0.2)),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Row(
                          children: [
                            Icon(Icons.check_circle,
                                color: AppColors.success, size: 16),
                            SizedBox(width: 6),
                            Text('Product Found!',
                                style: TextStyle(
                                    color: AppColors.success,
                                    fontWeight: FontWeight.bold,
                                    fontSize: 12)),
                          ],
                        ),
                        const SizedBox(height: 8),
                        Text(foundProduct!['name'] ?? '',
                            style: const TextStyle(
                                fontWeight: FontWeight.bold,
                                color: AppColors.textPrimary,
                                fontSize: 14)),
                        const SizedBox(height: 4),
                        Text(
                          foundProduct!['weight_based'] == true
                              ? 'Rs ${foundProduct!['price_per_kg']}/kg'
                              : 'Rs ${foundProduct!['price_per_unit']}/piece',
                          style: const TextStyle(
                              fontSize: 12, color: AppColors.textSecondary),
                        ),
                        if (qtyCtrl.text.isNotEmpty) ...[
                          const Divider(height: 12),
                          Builder(builder: (context) {
                            final raw = double.tryParse(qtyCtrl.text
                                    .replaceAll(RegExp(r'[^0-9.]'), '')) ??
                                0;
                            final isGrams =
                                qtyCtrl.text.toLowerCase().contains('g');
                            final isWeight =
                                foundProduct!['weight_based'] == true;
                            double total = 0;
                            String detail = '';
                            if (isWeight) {
                              final kg = isGrams ? raw / 1000 : raw;
                              final pricePerKg =
                                  (foundProduct!['price_per_kg'] ?? 0)
                                      .toDouble();
                              total = pricePerKg * kg;
                              detail =
                                  '${kg.toStringAsFixed(3)}kg × Rs $pricePerKg';
                            } else {
                              final qty = raw.toInt();
                              final pricePerUnit =
                                  (foundProduct!['price_per_unit'] ?? 0)
                                      .toDouble();
                              total = pricePerUnit * qty;
                              detail = '$qty × Rs $pricePerUnit';
                            }
                            return Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text(detail,
                                    style: const TextStyle(
                                        fontSize: 12,
                                        color: AppColors.textSecondary)),
                                Text('Rs ${total.toStringAsFixed(0)}',
                                    style: const TextStyle(
                                        fontSize: 16,
                                        fontWeight: FontWeight.bold,
                                        color: AppColors.primary)),
                              ],
                            );
                          }),
                        ],
                      ],
                    ),
                  ),
                ],
                if (error.isNotEmpty) ...[
                  const SizedBox(height: 10),
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: AppColors.error.withOpacity(0.06),
                      borderRadius: BorderRadius.circular(8),
                      border:
                          Border.all(color: AppColors.error.withOpacity(0.2)),
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.error_outline,
                            color: AppColors.error, size: 16),
                        const SizedBox(width: 8),
                        Text(error,
                            style: const TextStyle(
                                color: AppColors.error, fontSize: 12)),
                      ],
                    ),
                  ),
                ],
                const SizedBox(height: 20),
                SizedBox(
                  width: double.infinity,
                  height: 50,
                  child: ElevatedButton.icon(
                    onPressed: searching
                        ? null
                        : () async {
                            final name = nameCtrl.text.trim();
                            final qtyText = qtyCtrl.text.trim();
                            if (name.isEmpty) {
                              setS(() => error = 'Please enter product name');
                              return;
                            }
                            if (qtyText.isEmpty) {
                              setS(() =>
                                  error = 'Please enter weight or quantity');
                              return;
                            }
                            setS(() {
                              searching = true;
                              error = '';
                            });
                            try {
                              final res = await http.get(Uri.parse(
                                  '$_apiBase/product/search?name=$name'));
                              if (res.statusCode == 200) {
                                final data = json.decode(res.body);
                                if (data['product'] != null) {
                                  setS(() {
                                    foundProduct = Map<String, dynamic>.from(
                                        data['product']);
                                    searching = false;
                                  });
                                  if (qtyText.isNotEmpty) {
                                    final raw = double.tryParse(
                                            qtyText.replaceAll(
                                                RegExp(r'[^0-9.]'), '')) ??
                                        0;
                                    final isGrams =
                                        qtyText.toLowerCase().contains('g');
                                    final isWeight =
                                        foundProduct!['weight_based'] == true;
                                    if (isWeight) {
                                      final kg = isGrams ? raw / 1000 : raw;
                                      final pricePerKg =
                                          (foundProduct!['price_per_kg'] ?? 0)
                                              .toDouble();
                                      Navigator.pop(context);
                                      _addToCart(
                                        name: foundProduct!['name'],
                                        brand: foundProduct!['brand'] ?? '',
                                        price: pricePerKg,
                                        isWeight: true,
                                        weightKg: kg,
                                        productId: foundProduct!['id'],
                                      );
                                    } else {
                                      final qty = raw.toInt();
                                      final pricePerUnit =
                                          (foundProduct!['price_per_unit'] ?? 0)
                                              .toDouble();
                                      Navigator.pop(context);
                                      for (int i = 0; i < qty; i++) {
                                        _addToCart(
                                          name: foundProduct!['name'],
                                          brand: foundProduct!['brand'] ?? '',
                                          price: pricePerUnit,
                                          isWeight: false,
                                          productId: foundProduct!['id'],
                                          category: foundProduct!['category'],
                                          priceDozen: (foundProduct!['price_per_dozen']
                                                  as num?)
                                              ?.toDouble(),
                                        );
                                      }
                                    }
                                    setState(() {
                                      _statusMessage =
                                          '✅ Added: ${foundProduct!['name']}';
                                      _statusColor = AppColors.success;
                                    });
                                  }
                                } else {
                                  setS(() {
                                    error =
                                        'Product "$name" not found in database';
                                    searching = false;
                                  });
                                }
                              }
                            } catch (e) {
                              setS(() {
                                error = 'Connection error — check server';
                                searching = false;
                              });
                            }
                          },
                    icon: searching
                        ? const SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(
                                color: Colors.white, strokeWidth: 2))
                        : const Icon(Icons.check_circle_outline, size: 18),
                    label: Text(searching ? 'Searching...' : 'Process',
                        style: const TextStyle(
                            fontSize: 15, fontWeight: FontWeight.bold)),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.primary,
                      foregroundColor: Colors.white,
                      shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(12)),
                      elevation: 0,
                    ),
                  ),
                ),
                const SizedBox(height: 8),
              ],
            ),
          ),
        ),
      ),
    );
  }

  // ── Barcode Scanner ───────────────────────────────────────────────────────
  Future<void> _showBarcodeEntry() async {
    // Release main camera so mobile_scanner can use it
    await _cameraController?.dispose();
    _cameraController = null;
    if (!mounted) return;
    setState(() => _cameraInitialized = false);

    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => _BarcodeScannerScreen(
          onScanned: (code) => _lookupBarcodeFromScanner(code),
        ),
      ),
    );

    // Reinitialize main camera after scanner closes
    if (mounted) await _initCamera();
  }

  Future<void> _lookupBarcodeFromScanner(String barcode) async {
    if (barcode.trim().isEmpty) return;
    setState(() {
      _statusMessage = '🔍 Looking up barcode...';
      _statusColor = AppColors.gold;
    });
    try {
      final response =
          await http.get(Uri.parse('$_apiBase/product/barcode/$barcode'));
      if (response.statusCode == 200) {
        final data = json.decode(response.body);
        if (data['product'] != null) {
          final p = data['product'];
          final isWeight = p['weight_based'] == true;
          if (isWeight) {
            _addToCart(
              name: p['name'],
              brand: p['brand'] ?? '',
              price: (p['price_per_kg'] ?? 0).toDouble(),
              isWeight: true,
              weightKg: 0,
              productId: p['id'],
            );
            setState(() {
              _statusMessage =
                  '✅ Added via barcode: ${p['name']} — enter weight in cart';
              _statusColor = AppColors.success;
            });
          } else {
            _addToCart(
              name: p['name'],
              brand: p['brand'] ?? '',
              price: (p['price_per_unit'] ?? 0).toDouble(),
              isWeight: false,
              productId: p['id'],
              category: p['category'],
              priceDozen: (p['price_per_dozen'] as num?)?.toDouble(),
            );
            setState(() {
              _statusMessage = '✅ Added via barcode: ${p['name']}';
              _statusColor = AppColors.success;
            });
          }
        } else {
          setState(() {
            _statusMessage = '⚠️ Barcode not found in database';
            _statusColor = AppColors.error;
          });
          _showErrorSnack('Product not found for barcode: $barcode');
        }
      }
    } catch (e) {
      setState(() {
        _statusMessage = '❌ Connection error';
        _statusColor = AppColors.error;
      });
      _showErrorSnack('Connection error — check server');
    }
  }

  // ── Payment Method Dialog ─────────────────────────────────────────────────
  void _showPaymentMethodDialog() {
    if (_cartItems.isEmpty) return;
    String selected = 'Cash';
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (context) => StatefulBuilder(
        builder: (context, setS) => Padding(
          padding: EdgeInsets.fromLTRB(
              20, 20, 20, MediaQuery.of(context).viewInsets.bottom + 20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Center(
                child: Container(
                    width: 40,
                    height: 4,
                    decoration: BoxDecoration(
                        color: AppColors.border,
                        borderRadius: BorderRadius.circular(2))),
              ),
              const SizedBox(height: 16),
              const Text('Select Payment Method',
                  style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                      color: AppColors.textPrimary)),
              const SizedBox(height: 4),
              Text('Total: Rs ${_cartTotal.toStringAsFixed(0)}',
                  style: const TextStyle(
                      fontSize: 13, color: AppColors.textSecondary)),
              const SizedBox(height: 16),
              ...[
                ('Cash', Icons.money_outlined),
                ('Card', Icons.credit_card_outlined),
                ('JazzCash', Icons.phone_android_outlined),
                ('EasyPaisa', Icons.phone_android_outlined),
              ].map((opt) {
                final isSelected = selected == opt.$1;
                return GestureDetector(
                  onTap: () => setS(() => selected = opt.$1),
                  child: Container(
                    margin: const EdgeInsets.only(bottom: 10),
                    padding: const EdgeInsets.symmetric(
                        horizontal: 16, vertical: 13),
                    decoration: BoxDecoration(
                      color: isSelected
                          ? AppColors.primary.withOpacity(0.06)
                          : AppColors.white,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(
                        color: isSelected
                            ? AppColors.primary
                            : AppColors.border.withOpacity(0.4),
                        width: isSelected ? 1.5 : 1,
                      ),
                    ),
                    child: Row(
                      children: [
                        Icon(opt.$2,
                            color: isSelected
                                ? AppColors.primary
                                : AppColors.textSecondary,
                            size: 22),
                        const SizedBox(width: 12),
                        Text(opt.$1,
                            style: TextStyle(
                                fontSize: 14,
                                fontWeight: isSelected
                                    ? FontWeight.w600
                                    : FontWeight.normal,
                                color: isSelected
                                    ? AppColors.primary
                                    : AppColors.textPrimary)),
                        const Spacer(),
                        if (isSelected)
                          const Icon(Icons.check_circle,
                              color: AppColors.primary, size: 20),
                      ],
                    ),
                  ),
                );
              }),
              const SizedBox(height: 6),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  onPressed: () {
                    Navigator.pop(context);
                    _generateBill(selected);
                  },
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.primary,
                    foregroundColor: Colors.white,
                    shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12)),
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    elevation: 0,
                  ),
                  child: const Text('Confirm',
                      style:
                          TextStyle(fontSize: 15, fontWeight: FontWeight.bold)),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  // ── Generate Bill ─────────────────────────────────────────────────────────
  Future<void> _generateBill(String paymentMethod) async {
    if (_cartItems.isEmpty) return;

    setState(() {
      _statusMessage = '💳 Processing payment...';
      _statusColor = AppColors.gold;
    });

    try {
      final billId = 'VP-${DateTime.now().millisecondsSinceEpoch}';

      final billResponse = await http.post(
        Uri.parse('$_apiBase/generate-bill'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'products': _cartItems
              .map((item) => {
                    'name': item['name'],
                    'brand': item['brand'],
                    'weight_based': item['is_weight'],
                    'price_per_unit': item['is_weight'] ? 0 : item['price'],
                    'price_per_kg': item['is_weight'] ? item['price'] : 0,
                    'weight_kg': item['weight_kg'],
                    'quantity': item['is_weight'] ? 1 : (item['quantity'] ?? 1),
                  })
              .toList(),
        }),
      );
      if (billResponse.statusCode != 200) {
        throw Exception('Bill generation failed');
      }

      // weight_controller is a TextEditingController and isn't JSON-encodable
      final itemsForJson = _cartItems.map((item) {
        final copy = Map<String, dynamic>.from(item);
        copy.remove('weight_controller');
        return copy;
      }).toList();

      final txResponse = await http.post(
        Uri.parse('$_apiBase/save-transaction'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'bill_id': billId,
          'cashier': widget.fullName,
          'total': _cartTotal,
          'items_count': _cartItems.length,
          'items_json': json.encode(itemsForJson),
          'payment_method': paymentMethod,
          'status': 'Paid',
        }),
      );
      if (txResponse.statusCode != 200) {
        throw Exception('Transaction save failed');
      }

      for (final item in _cartItems) {
        if (item['product_id'] != null && item['is_weight'] == false) {
          final qty = (item['quantity'] ?? 1) as int;
          final stockResponse = await http.put(
            Uri.parse('$_apiBase/product/stock/${item['product_id']}'),
            headers: {'Content-Type': 'application/json'},
            body: json.encode({'quantity': -qty}),
          );
          if (stockResponse.statusCode != 200) {
            throw Exception('Stock update failed for ${item['name']}');
          }
        }
      }

      // All steps succeeded — show receipt
      setState(() {
        _statusMessage = '✅ Transaction complete!';
        _statusColor = AppColors.success;
      });
      _showReceiptDialog(billId, paymentMethod);
    } catch (e) {
      setState(() {
        _statusMessage = '❌ Transaction failed! Please try again.';
        _statusColor = AppColors.error;
      });
      _showTransactionFailedDialog();
    }
  }

  void _showTransactionFailedDialog() {
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: const Row(
          children: [
            Icon(Icons.error_outline, color: AppColors.error),
            SizedBox(width: 8),
            Text('Transaction Failed'),
          ],
        ),
        content: const Text(
          'Could not complete the transaction.\n'
          'Please check your connection and try again.',
        ),
        actions: [
          ElevatedButton(
            onPressed: () => Navigator.pop(context),
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.primary,
            ),
            child: const Text('Try Again', style: TextStyle(color: Colors.white)),
          ),
        ],
      ),
    );
  }

  void _showReceiptDialog(String billId, String paymentMethod) {
    final now = DateTime.now();
    final timeStr =
        '${now.day.toString().padLeft(2, '0')}-${now.month.toString().padLeft(2, '0')}-${now.year} ${now.hour.toString().padLeft(2, '0')}:${now.minute.toString().padLeft(2, '0')}';

    showDialog(
      context: context,
      builder: (context) => Dialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        child: Container(
          padding: const EdgeInsets.all(24),
          decoration: BoxDecoration(
            color: AppColors.white,
            borderRadius: BorderRadius.circular(20),
          ),
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    gradient: const LinearGradient(
                        colors: [AppColors.primary, Color(0xFF0D5C56)]),
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: Column(
                    children: [
                      const Icon(Icons.check_circle,
                          color: Colors.white, size: 36),
                      const SizedBox(height: 8),
                      const Text('Transaction Complete!',
                          style: TextStyle(
                              color: Colors.white,
                              fontWeight: FontWeight.bold,
                              fontSize: 16)),
                      const SizedBox(height: 4),
                      Text('VisionPay — AI Grocery Billing',
                          style: TextStyle(
                              color: Colors.white.withOpacity(0.8),
                              fontSize: 11)),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                _receiptRow('Bill ID', billId),
                _receiptRow('Cashier', widget.fullName),
                _receiptRow('Date & Time', timeStr),
                _receiptRow('Payment', paymentMethod),
                _receiptRow('Status', 'Paid ✅'),
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: AppColors.background,
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Column(
                    children: [
                      const Row(
                        children: [
                          Expanded(
                              child: Text('Item',
                                  style: TextStyle(
                                      fontWeight: FontWeight.bold,
                                      fontSize: 12,
                                      color: AppColors.textSecondary))),
                          Text('Price',
                              style: TextStyle(
                                  fontWeight: FontWeight.bold,
                                  fontSize: 12,
                                  color: AppColors.textSecondary)),
                        ],
                      ),
                      const Divider(height: 10),
                      ..._cartItems.map((item) => Padding(
                            padding: const EdgeInsets.symmetric(vertical: 4),
                            child: Row(
                              children: [
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: [
                                      Text(item['name'],
                                          style: const TextStyle(
                                              fontSize: 12,
                                              color: AppColors.textPrimary,
                                              fontWeight: FontWeight.w500)),
                                      if (item['is_weight'] == true)
                                        Text(
                                            '${item['weight_kg']?.toStringAsFixed(3)}kg × Rs ${item['price']}',
                                            style: const TextStyle(
                                                fontSize: 10,
                                                color:
                                                    AppColors.textSecondary))
                                      else if ((item['quantity'] ?? 1) > 1)
                                        Text(
                                            '${item['quantity']} × Rs ${item['price']}',
                                            style: const TextStyle(
                                                fontSize: 10,
                                                color:
                                                    AppColors.textSecondary)),
                                    ],
                                  ),
                                ),
                                Text(
                                    'Rs ${(item['total'] as double).toStringAsFixed(0)}',
                                    style: const TextStyle(
                                        fontWeight: FontWeight.w600,
                                        color: AppColors.primary,
                                        fontSize: 12)),
                              ],
                            ),
                          )),
                    ],
                  ),
                ),
                const SizedBox(height: 10),
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                  decoration: BoxDecoration(
                    color: AppColors.primary.withOpacity(0.06),
                    borderRadius: BorderRadius.circular(10),
                    border:
                        Border.all(color: AppColors.primary.withOpacity(0.2)),
                  ),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text('TOTAL',
                          style: TextStyle(
                              fontWeight: FontWeight.bold,
                              fontSize: 16,
                              color: AppColors.textPrimary)),
                      Text('Rs ${_cartTotal.toStringAsFixed(0)}',
                          style: const TextStyle(
                              fontWeight: FontWeight.bold,
                              fontSize: 22,
                              color: AppColors.primary)),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                const Text('Thank you for shopping!',
                    style: TextStyle(
                        fontSize: 12, color: AppColors.textSecondary)),
                const SizedBox(height: 16),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: () => Navigator.pop(context),
                        icon: const Icon(Icons.print_outlined,
                            size: 16, color: AppColors.primary),
                        label: const Text('Print',
                            style: TextStyle(color: AppColors.primary)),
                        style: OutlinedButton.styleFrom(
                          side: const BorderSide(color: AppColors.primary),
                          shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(10)),
                          padding: const EdgeInsets.symmetric(vertical: 12),
                        ),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: ElevatedButton.icon(
                        onPressed: () {
                          Navigator.pop(context);
                          setState(() {
                            _clearCart();
                            _statusMessage = '🔄 Ready — New sale';
                            _statusColor = AppColors.textSecondary;
                          });
                          _broadcastCartClear();
                          _resumeCamera();
                        },
                        icon: const Icon(Icons.refresh, size: 16),
                        label: const Text('New Sale'),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: AppColors.primary,
                          foregroundColor: Colors.white,
                          shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(10)),
                          padding: const EdgeInsets.symmetric(vertical: 12),
                        ),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _receiptRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label,
              style: const TextStyle(
                  fontSize: 12, color: AppColors.textSecondary)),
          Text(value,
              style: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: AppColors.textPrimary)),
        ],
      ),
    );
  }

  // ── UI ────────────────────────────────────────────────────────────────────
  @override
  Widget build(BuildContext context) {
    final isWide = MediaQuery.of(context).size.width > 600;

    return PopScope(
      canPop: false,
      child: Scaffold(
        backgroundColor: const Color(0xFFF0FDFA),
        appBar: _buildAppBar(),
        body: Column(
          children: [
            _buildStatusBar(),
            Expanded(
              child: isWide
                  ? Row(
                      children: [
                        Expanded(flex: 3, child: _buildCameraPanel()),
                        Expanded(flex: 2, child: _buildCartPanel()),
                      ],
                    )
                  : Column(
                      children: [
                        Expanded(flex: 5, child: _buildCameraPanel()),
                        Expanded(flex: 2, child: _buildCartPanel()),
                      ],
                    ),
            ),
          ],
        ),
      ),
    );
  }

  PreferredSizeWidget _buildAppBar() {
    return AppBar(
      backgroundColor: AppColors.white,
      elevation: 0,
      automaticallyImplyLeading: false,
      title: Row(
        children: [
          Container(
            width: 34,
            height: 34,
            decoration: BoxDecoration(
              gradient: const LinearGradient(
                  colors: [AppColors.primary, AppColors.accent]),
              borderRadius: BorderRadius.circular(8),
            ),
            child: const Icon(Icons.visibility, color: Colors.white, size: 17),
          ),
          const SizedBox(width: 10),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text('VisionPay',
                  style: TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.bold,
                      color: AppColors.textPrimary)),
              Text('Cashier: ${widget.fullName}',
                  style: const TextStyle(
                      fontSize: 10, color: AppColors.textSecondary)),
            ],
          ),
        ],
      ),
      actions: [
        Container(
          margin: const EdgeInsets.symmetric(vertical: 10, horizontal: 4),
          padding: const EdgeInsets.symmetric(horizontal: 10),
          decoration: BoxDecoration(
            color: AppColors.success.withOpacity(0.1),
            borderRadius: BorderRadius.circular(20),
            border: Border.all(color: AppColors.success.withOpacity(0.3)),
          ),
          child: Row(
            children: [
              Container(
                  width: 6,
                  height: 6,
                  decoration: const BoxDecoration(
                      color: AppColors.success, shape: BoxShape.circle)),
              const SizedBox(width: 5),
              const Text('Online',
                  style: TextStyle(
                      fontSize: 11,
                      color: AppColors.success,
                      fontWeight: FontWeight.w600)),
            ],
          ),
        ),
        IconButton(
          icon: const Icon(Icons.logout, color: AppColors.error),
          onPressed: () => Navigator.pushAndRemoveUntil(
            context,
            MaterialPageRoute(builder: (_) => const LoginScreen()),
            (route) => false,
          ),
        ),
      ],
    );
  }

  Widget _buildStatusBar() {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      decoration: BoxDecoration(
        color: _statusColor.withOpacity(0.08),
        border:
            Border(bottom: BorderSide(color: _statusColor.withOpacity(0.2))),
      ),
      child: Row(
        children: [
          Container(
              width: 8,
              height: 8,
              decoration:
                  BoxDecoration(color: _statusColor, shape: BoxShape.circle)),
          const SizedBox(width: 8),
          Text(_statusMessage,
              style: TextStyle(
                  fontSize: 12,
                  color: _statusColor,
                  fontWeight: FontWeight.w600)),
        ],
      ),
    );
  }

  Widget _buildCameraPanel() {
    return Container(
      margin: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.primary.withOpacity(0.2)),
        boxShadow: [
          BoxShadow(
              color: AppColors.primary.withOpacity(0.06),
              blurRadius: 10,
              offset: const Offset(0, 4))
        ],
      ),
      child: Column(
        children: [
          // Header
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            decoration: const BoxDecoration(
              gradient: LinearGradient(
                  colors: [AppColors.primary, Color(0xFF0D5C56)]),
              borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
            ),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Row(
                  children: [
                    Icon(Icons.camera_alt, color: Colors.white, size: 16),
                    SizedBox(width: 6),
                    Text('Camera Feed',
                        style: TextStyle(
                            color: Colors.white,
                            fontWeight: FontWeight.bold,
                            fontSize: 13)),
                  ],
                ),
                Row(
                  children: [
                    // Tare button
                    GestureDetector(
                      onTap: () async {
                        try {
                          await http
                              .post(Uri.parse('$_weightBase/weight/tare'))
                              .timeout(const Duration(seconds: 3));
                          if (!mounted) return;
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(
                              content: Text('Scale zeroed ✅'),
                              backgroundColor: AppColors.success,
                              behavior: SnackBarBehavior.floating,
                              duration: Duration(seconds: 2),
                            ),
                          );
                        } catch (_) {}
                      },
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 8, vertical: 4),
                        decoration: BoxDecoration(
                          color: AppColors.gold.withOpacity(0.25),
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(
                              color: AppColors.gold.withOpacity(0.5)),
                        ),
                        child: const Row(
                          children: [
                            Icon(Icons.exposure_zero,
                                color: AppColors.gold, size: 13),
                            SizedBox(width: 3),
                            Text('Tare',
                                style: TextStyle(
                                    color: AppColors.gold,
                                    fontSize: 10,
                                    fontWeight: FontWeight.bold)),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    // Camera status pill
                    Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 8, vertical: 3),
                      decoration: BoxDecoration(
                        color: Colors.white.withOpacity(0.2),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Row(
                        children: [
                          Container(
                              width: 6,
                              height: 6,
                              decoration: BoxDecoration(
                                  color: _cameraInitialized
                                      ? const Color(0xFF4ADE80)
                                      : Colors.orange,
                                  shape: BoxShape.circle)),
                          const SizedBox(width: 4),
                          Text(_cameraInitialized ? 'LIVE' : 'NO CAM',
                              style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 10,
                                  fontWeight: FontWeight.bold)),
                        ],
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),

          // Camera preview or placeholder
          Expanded(
            child: _cameraInitialized && _cameraController != null
                ? ClipRect(
                    child: SizedBox.expand(
                      child: FittedBox(
                        fit: BoxFit.cover,
                        child: SizedBox(
                          width: _cameraController!.value.previewSize?.height ??
                              1920,
                          height: _cameraController!.value.previewSize?.width ??
                              1080,
                          child: CameraPreview(_cameraController!),
                        ),
                      ),
                    ),
                  )
                : Container(
                    margin: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: const Color(0xFF042F2E),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(
                            _cameraFailed
                                ? Icons.smartphone_outlined
                                : Icons.camera_alt_outlined,
                            size: 56, color: Colors.white.withOpacity(0.2)),
                        const SizedBox(height: 10),
                        Text(
                            _cameraFailed
                                ? 'Use Mobile Phone Camera for AI Detection'
                                : 'Use Mobile Phone for Detection',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                                fontSize: 14,
                                fontWeight: FontWeight.w600,
                                color: Colors.white.withOpacity(0.5))),
                        const SizedBox(height: 4),
                        Text(
                            _cameraFailed
                                ? 'Laptop view shows cart in real-time'
                                : 'Point a phone camera at products to detect',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                                fontSize: 11,
                                color: Colors.white.withOpacity(0.3))),
                        if (!_cameraFailed) ...[
                          const SizedBox(height: 2),
                          Text("Tap 'Capture & Detect' to scan",
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                  fontSize: 11,
                                  color: Colors.white.withOpacity(0.3))),
                        ],
                      ],
                    ),
                  ),
          ),

          // Buttons
          Padding(
            padding: const EdgeInsets.fromLTRB(10, 0, 10, 10),
            child: Column(
              children: [
                SizedBox(
                  width: double.infinity,
                  height: 44,
                  child: ElevatedButton.icon(
                    onPressed: _isDetecting ? null : _captureAndDetect,
                    icon: _isDetecting
                        ? const SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(
                                color: Colors.white, strokeWidth: 2))
                        : const Icon(Icons.camera_alt, size: 18),
                    label: Text(
                        _isDetecting ? 'Detecting...' : 'Capture & Detect',
                        style: const TextStyle(fontWeight: FontWeight.bold)),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.primary,
                      foregroundColor: Colors.white,
                      shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(10)),
                      elevation: 0,
                    ),
                  ),
                ),
                const SizedBox(height: 6),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: _showManualEntry,
                        icon: const Icon(Icons.edit_outlined, size: 14),
                        label: const Text('Manual',
                            style: TextStyle(fontSize: 12)),
                        style: OutlinedButton.styleFrom(
                          foregroundColor: AppColors.primary,
                          side: BorderSide(
                              color: AppColors.primary.withOpacity(0.6)),
                          shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(8)),
                          padding: const EdgeInsets.symmetric(vertical: 8),
                        ),
                      ),
                    ),
                    const SizedBox(width: 6),
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: _showBarcodeEntry,
                        icon: const Icon(Icons.qr_code, size: 14),
                        label: const Text('Barcode',
                            style: TextStyle(fontSize: 12)),
                        style: OutlinedButton.styleFrom(
                          foregroundColor: AppColors.gold,
                          side: BorderSide(
                              color: AppColors.gold.withOpacity(0.6)),
                          shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(8)),
                          padding: const EdgeInsets.symmetric(vertical: 8),
                        ),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildFixedCartCard(int index, Map<String, dynamic> item) {
    return Row(
      children: [
        Container(
          width: 32,
          height: 32,
          decoration: BoxDecoration(
            color: AppColors.primary.withOpacity(0.1),
            borderRadius: BorderRadius.circular(8),
          ),
          child: const Icon(Icons.label_outline,
              color: AppColors.primary, size: 16),
        ),
        const SizedBox(width: 8),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(item['name'],
                  style: const TextStyle(
                      fontWeight: FontWeight.w600,
                      fontSize: 12,
                      color: AppColors.textPrimary)),
              Text(
                  item['category'] == 'Dozen' && item['price_per_dozen'] != null
                      ? 'Rs.${(item['price'] as double).toStringAsFixed(0)}/piece '
                          '(Rs.${(item['price_per_dozen'] as num).toStringAsFixed(0)}/dozen)'
                      : (item['brand'] ?? ''),
                  style: const TextStyle(
                      fontSize: 10, color: AppColors.textSecondary)),
            ],
          ),
        ),
        Row(
          children: [
            GestureDetector(
              onTap: () => _decreaseQty(index),
              child: Container(
                width: 22,
                height: 22,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  color: AppColors.primary.withOpacity(0.1),
                  borderRadius: BorderRadius.circular(6),
                ),
                child: const Icon(Icons.remove,
                    size: 14, color: AppColors.primary),
              ),
            ),
            SizedBox(
              width: 26,
              child: Text('${item['quantity'] ?? 1}',
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                      fontWeight: FontWeight.bold,
                      fontSize: 13,
                      color: AppColors.textPrimary)),
            ),
            GestureDetector(
              onTap: () => _increaseQty(index),
              child: Container(
                width: 22,
                height: 22,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  color: AppColors.primary,
                  borderRadius: BorderRadius.circular(6),
                ),
                child: const Icon(Icons.add, size: 14, color: Colors.white),
              ),
            ),
          ],
        ),
        const SizedBox(width: 8),
        Text('Rs ${(item['total'] as double).toStringAsFixed(0)}',
            style: const TextStyle(
                fontWeight: FontWeight.bold,
                color: AppColors.primary,
                fontSize: 12)),
        const SizedBox(width: 6),
        GestureDetector(
          onTap: () => _removeItem(index),
          child: const Icon(Icons.close, size: 14, color: AppColors.error),
        ),
      ],
    );
  }

  Widget _buildWeightCartCard(int index, Map<String, dynamic> item) {
    final weightKg = (item['weight_kg'] as num?)?.toDouble() ?? 0;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Container(
              width: 32,
              height: 32,
              decoration: BoxDecoration(
                color: AppColors.gold.withOpacity(0.15),
                borderRadius: BorderRadius.circular(8),
              ),
              child: const Icon(Icons.scale, color: AppColors.gold, size: 16),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(item['name'],
                      style: const TextStyle(
                          fontWeight: FontWeight.w600,
                          fontSize: 12,
                          color: AppColors.textPrimary)),
                  Text('Rs ${(item['price'] as double).toStringAsFixed(0)}/kg',
                      style: const TextStyle(
                          fontSize: 10, color: AppColors.textSecondary)),
                ],
              ),
            ),
            GestureDetector(
              onTap: () => _removeItem(index),
              child:
                  const Icon(Icons.close, size: 14, color: AppColors.error),
            ),
          ],
        ),
        const SizedBox(height: 8),
        Row(
          children: [
            ElevatedButton.icon(
              onPressed: () => _readWeightForItem(index),
              icon: const Icon(Icons.sensors, size: 13),
              label: const Text('Read Scale', style: TextStyle(fontSize: 11)),
              style: ElevatedButton.styleFrom(
                backgroundColor: AppColors.accent,
                foregroundColor: Colors.white,
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                minimumSize: Size.zero,
                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                shape:
                    RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
                elevation: 0,
              ),
            ),
            const SizedBox(width: 8),
            SizedBox(
              width: 80,
              height: 34,
              child: TextField(
                controller: item['weight_controller'] as TextEditingController?,
                keyboardType: const TextInputType.numberWithOptions(decimal: true),
                style: const TextStyle(fontSize: 12),
                onChanged: (v) => _updateWeight(index, v),
                decoration: InputDecoration(
                  suffixText: 'kg',
                  suffixStyle: const TextStyle(fontSize: 10),
                  isDense: true,
                  contentPadding:
                      const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                  filled: true,
                  fillColor: AppColors.white,
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(8),
                    borderSide: BorderSide(color: AppColors.border.withOpacity(0.4)),
                  ),
                ),
              ),
            ),
            const SizedBox(width: 8),
            if (weightKg > 0)
              Expanded(
                child: Text('= Rs ${(item['total'] as double).toStringAsFixed(0)}',
                    textAlign: TextAlign.right,
                    style: const TextStyle(
                        color: AppColors.primary,
                        fontWeight: FontWeight.bold,
                        fontSize: 12)),
              ),
          ],
        ),
      ],
    );
  }

  Widget _buildCartPanel() {
    return Container(
      margin: const EdgeInsets.fromLTRB(0, 10, 10, 10),
      decoration: BoxDecoration(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.gold.withOpacity(0.3)),
        boxShadow: [
          BoxShadow(
              color: AppColors.gold.withOpacity(0.06),
              blurRadius: 10,
              offset: const Offset(0, 4))
        ],
      ),
      child: Column(
        children: [
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            decoration: const BoxDecoration(
              gradient:
                  LinearGradient(colors: [AppColors.gold, Color(0xFFE08B00)]),
              borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
            ),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Row(
                  children: [
                    Icon(Icons.shopping_cart, color: Colors.white, size: 16),
                    SizedBox(width: 6),
                    Text('Cart',
                        style: TextStyle(
                            color: Colors.white,
                            fontWeight: FontWeight.bold,
                            fontSize: 13)),
                  ],
                ),
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                  decoration: BoxDecoration(
                    color: Colors.white.withOpacity(0.2),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text('${_cartItems.length} items',
                      style: const TextStyle(
                          color: Colors.white,
                          fontSize: 10,
                          fontWeight: FontWeight.bold)),
                ),
              ],
            ),
          ),
          Expanded(
            child: _cartItems.isEmpty
                ? Center(
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(Icons.shopping_cart_outlined,
                            size: 40, color: AppColors.gold.withOpacity(0.3)),
                        const SizedBox(height: 8),
                        const Text('Cart is empty',
                            style: TextStyle(
                                color: AppColors.textSecondary, fontSize: 12)),
                      ],
                    ),
                  )
                : ListView.builder(
                    padding: const EdgeInsets.all(8),
                    physics: const AlwaysScrollableScrollPhysics(),
                    itemCount: _cartItems.length,
                    itemBuilder: (context, index) {
                      final item = _cartItems[index];
                      return Container(
                        margin: const EdgeInsets.only(bottom: 6),
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: AppColors.background,
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(
                              color: AppColors.border.withOpacity(0.3)),
                        ),
                        child: item['is_weight'] == true
                            ? _buildWeightCartCard(index, item)
                            : _buildFixedCartCard(index, item),
                      );
                    },
                  ),
          ),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: AppColors.background,
              borderRadius:
                  const BorderRadius.vertical(bottom: Radius.circular(16)),
              border: Border(
                  top: BorderSide(color: AppColors.border.withOpacity(0.3))),
            ),
            child: Column(
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text('Items',
                        style: TextStyle(
                            fontSize: 11, color: AppColors.textSecondary)),
                    Text('${_cartItems.length}',
                        style: const TextStyle(
                            fontSize: 11, color: AppColors.textPrimary)),
                  ],
                ),
                const SizedBox(height: 3),
                const Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text('Tax (0%)',
                        style: TextStyle(
                            fontSize: 11, color: AppColors.textSecondary)),
                    Text('Rs 0',
                        style: TextStyle(
                            fontSize: 11, color: AppColors.textSecondary)),
                  ],
                ),
                Divider(color: AppColors.border.withOpacity(0.3), height: 12),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text('TOTAL',
                        style: TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 14,
                            color: AppColors.textPrimary)),
                    Text('Rs ${_cartTotal.toStringAsFixed(0)}',
                        style: const TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 16,
                            color: AppColors.primary)),
                  ],
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    OutlinedButton(
                      onPressed: _cartItems.isEmpty
                          ? null
                          : () {
                              setState(_clearCart);
                              _broadcastCartClear();
                            },
                      style: OutlinedButton.styleFrom(
                        side:
                            BorderSide(color: AppColors.error.withOpacity(0.4)),
                        foregroundColor: AppColors.error,
                        shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(8)),
                        padding: const EdgeInsets.symmetric(
                            horizontal: 12, vertical: 8),
                      ),
                      child:
                          const Text('Clear', style: TextStyle(fontSize: 12)),
                    ),
                    const SizedBox(width: 6),
                    Expanded(
                      child: ElevatedButton(
                        onPressed: _cartItems.isEmpty ? null : _showPaymentMethodDialog,
                        style: ElevatedButton.styleFrom(
                          backgroundColor: AppColors.primary,
                          foregroundColor: Colors.white,
                          shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(8)),
                          padding: const EdgeInsets.symmetric(vertical: 10),
                          elevation: 0,
                        ),
                        child: const Text('Generate Bill',
                            style: TextStyle(
                                fontWeight: FontWeight.bold, fontSize: 12)),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

// ── Barcode Scanner Screen ────────────────────────────────────────────────────
class _BarcodeScannerScreen extends StatefulWidget {
  final Function(String) onScanned;
  const _BarcodeScannerScreen({required this.onScanned});

  @override
  State<_BarcodeScannerScreen> createState() => _BarcodeScannerScreenState();
}

class _BarcodeScannerScreenState extends State<_BarcodeScannerScreen> {
  final MobileScannerController _controller = MobileScannerController(
    detectionSpeed: DetectionSpeed.noDuplicates,
    facing: CameraFacing.back,
  );
  bool _scanned = false;
  bool _torchOn = false;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _onDetect(BarcodeCapture capture) {
    if (_scanned) return;
    final code = capture.barcodes.firstOrNull?.rawValue;
    if (code == null || code.isEmpty) return;
    setState(() => _scanned = true);
    Navigator.pop(context);
    widget.onScanned(code);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        backgroundColor: Colors.black,
        foregroundColor: Colors.white,
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => Navigator.pop(context),
        ),
        title: const Text('Scan Barcode',
            style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold)),
        actions: [
          IconButton(
            icon: Icon(
              _torchOn ? Icons.flash_on : Icons.flash_off,
              color: _torchOn ? AppColors.gold : Colors.white,
            ),
            onPressed: () {
              _controller.toggleTorch();
              setState(() => _torchOn = !_torchOn);
            },
          ),
        ],
      ),
      body: Stack(
        children: [
          // Camera feed
          MobileScanner(
            controller: _controller,
            onDetect: _onDetect,
          ),

          // Scan frame overlay
          Center(
            child: Container(
              width: 260,
              height: 160,
              decoration: BoxDecoration(
                border: Border.all(color: AppColors.gold, width: 3),
                borderRadius: BorderRadius.circular(14),
              ),
              child: Stack(
                children: [
                  // Corner accents
                  Positioned(top: -1, left: -1, child: _corner()),
                  Positioned(top: -1, right: -1,
                      child: Transform.rotate(angle: 1.5708, child: _corner())),
                  Positioned(bottom: -1, left: -1,
                      child: Transform.rotate(angle: -1.5708, child: _corner())),
                  Positioned(bottom: -1, right: -1,
                      child: Transform.rotate(angle: 3.1416, child: _corner())),
                ],
              ),
            ),
          ),

          // Instruction text
          Positioned(
            bottom: 80,
            left: 0,
            right: 0,
            child: Column(
              children: [
                const Icon(Icons.qr_code_scanner, color: AppColors.gold, size: 28),
                const SizedBox(height: 10),
                const Text(
                  'Point camera at product barcode',
                  textAlign: TextAlign.center,
                  style: TextStyle(
                      color: Colors.white,
                      fontSize: 15,
                      fontWeight: FontWeight.w500),
                ),
                const SizedBox(height: 4),
                Text(
                  'Barcode will scan automatically',
                  textAlign: TextAlign.center,
                  style: TextStyle(
                      color: Colors.white.withOpacity(0.6), fontSize: 12),
                ),
              ],
            ),
          ),

          // Dark overlay outside scan frame
          ColorFiltered(
            colorFilter: ColorFilter.mode(
                Colors.black.withOpacity(0.5), BlendMode.srcOut),
            child: Stack(
              children: [
                Container(
                    decoration: const BoxDecoration(
                        color: Colors.black,
                        backgroundBlendMode: BlendMode.dstOut)),
                Center(
                  child: Container(
                    width: 260,
                    height: 160,
                    decoration: BoxDecoration(
                      color: Colors.black,
                      borderRadius: BorderRadius.circular(14),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _corner() {
    return Container(
      width: 20,
      height: 20,
      decoration: const BoxDecoration(
        border: Border(
          top: BorderSide(color: AppColors.gold, width: 4),
          left: BorderSide(color: AppColors.gold, width: 4),
        ),
      ),
    );
  }
}
