import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:video_player/video_player.dart';

import '../../services/api_service.dart';
import '../../theme/app_theme.dart';

/// A ARS-style sound picker screen.
///
/// Returns the selected sound as a `Map<String, dynamic>` via Navigator.pop,
/// or null if the user dismisses without selecting.
class SoundPickerScreen extends StatefulWidget {
  const SoundPickerScreen({super.key});

  /// Show the sound picker and return the selected sound map, or null.
  static Future<Map<String, dynamic>?> show(BuildContext context) {
    return Navigator.of(context).push<Map<String, dynamic>>(
      MaterialPageRoute(builder: (_) => const SoundPickerScreen()),
    );
  }

  @override
  State<SoundPickerScreen> createState() => _SoundPickerScreenState();
}

class _SoundPickerScreenState extends State<SoundPickerScreen> {
  // ── Data ──────────────────────────────────────────────────────────────────
  List<Map<String, dynamic>> _trendingSounds = [];
  List<Map<String, dynamic>> _allSounds = [];
  bool _isLoadingTrending = true;
  bool _isLoadingAll = true;
  bool _isSearching = false;

  // ── Search ────────────────────────────────────────────────────────────────
  final TextEditingController _searchController = TextEditingController();
  Timer? _debounceTimer;

  // ── Selection ─────────────────────────────────────────────────────────────
  Map<String, dynamic>? _selectedSound;

  // ── Audio preview ─────────────────────────────────────────────────────────
  VideoPlayerController? _audioController;
  String? _playingSoundId;
  bool _isPlaying = false;

  @override
  void initState() {
    super.initState();
    _loadTrendingSounds();
    _loadAllSounds();
  }

  @override
  void dispose() {
    _searchController.dispose();
    _debounceTimer?.cancel();
    _disposeAudio();
    super.dispose();
  }

  // ── Data loading ──────────────────────────────────────────────────────────

  Future<void> _loadTrendingSounds() async {
    try {
      final sounds = await ApiService.instance.getTrendingSounds();
      if (mounted) {
        setState(() {
          _trendingSounds = sounds;
          _isLoadingTrending = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _isLoadingTrending = false);
    }
  }

  Future<void> _loadAllSounds({String? search}) async {
    setState(() => _isLoadingAll = true);
    try {
      final sounds = await ApiService.instance.getSounds(search: search);
      if (mounted) {
        setState(() {
          _allSounds = sounds;
          _isLoadingAll = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _isLoadingAll = false);
    }
  }

  void _onSearchChanged(String query) {
    _debounceTimer?.cancel();
    _debounceTimer = Timer(const Duration(milliseconds: 400), () {
      final trimmed = query.trim();
      if (trimmed.isEmpty) {
        setState(() => _isSearching = false);
        _loadAllSounds();
      } else {
        setState(() => _isSearching = true);
        _loadAllSounds(search: trimmed);
      }
    });
  }

  // ── Audio preview ─────────────────────────────────────────────────────────

  Future<void> _togglePlayback(Map<String, dynamic> sound) async {
    final soundId = sound['id']?.toString() ?? '';
    final audioUrl = sound['audio_url'] as String? ??
        sound['audioUrl'] as String? ??
        '';

    if (audioUrl.isEmpty) return;

    // If tapping the same sound that's playing, pause it
    if (_playingSoundId == soundId && _isPlaying) {
      await _audioController?.pause();
      setState(() => _isPlaying = false);
      return;
    }

    // If tapping the same sound that's paused, resume
    if (_playingSoundId == soundId && !_isPlaying) {
      await _audioController?.play();
      setState(() => _isPlaying = true);
      return;
    }

    // Different sound — dispose old and start new
    await _disposeAudio();

    setState(() {
      _playingSoundId = soundId;
      _isPlaying = false;
    });

    try {
      _audioController = VideoPlayerController.networkUrl(Uri.parse(audioUrl));
      await _audioController!.initialize();
      await _audioController!.play();
      if (mounted) setState(() => _isPlaying = true);

      // Listen for completion
      _audioController!.addListener(_onAudioUpdate);
    } catch (_) {
      if (mounted) {
        setState(() {
          _playingSoundId = null;
          _isPlaying = false;
        });
      }
    }
  }

  void _onAudioUpdate() {
    if (_audioController == null) return;
    final value = _audioController!.value;
    if (value.position >= value.duration && value.duration.inMilliseconds > 0) {
      if (mounted) setState(() => _isPlaying = false);
    }
  }

  Future<void> _disposeAudio() async {
    _audioController?.removeListener(_onAudioUpdate);
    await _audioController?.pause();
    await _audioController?.dispose();
    _audioController = null;
    _playingSoundId = null;
    _isPlaying = false;
  }

  // ── Selection ─────────────────────────────────────────────────────────────

  void _selectSound(Map<String, dynamic> sound) {
    HapticFeedback.selectionClick();
    setState(() => _selectedSound = sound);
  }

  void _confirmSelection() {
    if (_selectedSound != null) {
      Navigator.of(context).pop(_selectedSound);
    }
  }

  // ── Helpers ───────────────────────────────────────────────────────────────

  String _formatDuration(dynamic duration) {
    if (duration == null) return '0:00';
    final seconds = (duration is num)
        ? duration.toInt()
        : int.tryParse(duration.toString()) ?? 0;
    final m = seconds ~/ 60;
    final s = seconds % 60;
    return '$m:${s.toString().padLeft(2, '0')}';
  }

  String _formatUsedCount(dynamic count) {
    if (count == null) return '0';
    final n =
        (count is num) ? count.toInt() : int.tryParse(count.toString()) ?? 0;
    if (n >= 1000000) return '${(n / 1000000).toStringAsFixed(1)}M';
    if (n >= 1000) return '${(n / 1000).toStringAsFixed(1)}K';
    return n.toString();
  }

  String _getSoundId(Map<String, dynamic> sound) {
    return sound['id']?.toString() ?? '';
  }

  // ── Build ─────────────────────────────────────────────────────────────────

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.background,
      appBar: AppBar(
        backgroundColor: AppTheme.background,
        leading: IconButton(
          icon: const Icon(Icons.close_rounded, color: Colors.white),
          onPressed: () => Navigator.of(context).pop(),
        ),
        title: Text(
          'Sounds',
          style: GoogleFonts.manrope(
            fontSize: 18,
            fontWeight: FontWeight.w700,
            color: Colors.white,
          ),
        ),
        centerTitle: true,
      ),
      body: Column(
        children: [
          // Search field
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
            child: Container(
              height: 44,
              decoration: BoxDecoration(
                color: AppTheme.surfaceVariant,
                borderRadius: BorderRadius.circular(12),
              ),
              child: TextField(
                controller: _searchController,
                style: GoogleFonts.manrope(fontSize: 14, color: Colors.white),
                onChanged: _onSearchChanged,
                decoration: InputDecoration(
                  hintText: 'Search sounds...',
                  hintStyle: GoogleFonts.manrope(
                    fontSize: 14,
                    color: AppTheme.textMuted,
                  ),
                  prefixIcon: const Icon(
                    Icons.search_rounded,
                    color: AppTheme.textMuted,
                    size: 20,
                  ),
                  suffixIcon: _searchController.text.isNotEmpty
                      ? GestureDetector(
                          onTap: () {
                            _searchController.clear();
                            _onSearchChanged('');
                          },
                          child: const Icon(
                            Icons.close_rounded,
                            color: AppTheme.textMuted,
                            size: 18,
                          ),
                        )
                      : null,
                  border: InputBorder.none,
                  enabledBorder: InputBorder.none,
                  focusedBorder: InputBorder.none,
                  contentPadding: const EdgeInsets.symmetric(vertical: 12),
                ),
              ),
            ),
          ),

          // Content
          Expanded(
            child: _isSearching
                ? _buildSoundsList(_allSounds, _isLoadingAll)
                : _buildFullContent(),
          ),

          // Confirm button
          if (_selectedSound != null) _buildConfirmBar(),
        ],
      ),
    );
  }

  Widget _buildFullContent() {
    return CustomScrollView(
      slivers: [
        // Trending section header
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 12),
            child: Row(
              children: [
                const Icon(Icons.local_fire_department_rounded,
                    color: AppTheme.primary, size: 18),
                const SizedBox(width: 6),
                Text(
                  'Trending',
                  style: GoogleFonts.manrope(
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: Colors.white,
                  ),
                ),
              ],
            ),
          ),
        ),

        // Trending sounds (horizontal scroll)
        SliverToBoxAdapter(
          child: _isLoadingTrending
              ? const SizedBox(
                  height: 80,
                  child: Center(
                    child: CircularProgressIndicator(color: AppTheme.primary),
                  ),
                )
              : _trendingSounds.isEmpty
                  ? Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 16),
                      child: Text(
                        'No trending sounds',
                        style: GoogleFonts.manrope(
                          fontSize: 13,
                          color: AppTheme.textMuted,
                        ),
                      ),
                    )
                  : SizedBox(
                      height: 80,
                      child: ListView.builder(
                        scrollDirection: Axis.horizontal,
                        padding: const EdgeInsets.symmetric(horizontal: 16),
                        itemCount: _trendingSounds.length,
                        itemBuilder: (ctx, i) =>
                            _buildTrendingItem(_trendingSounds[i]),
                      ),
                    ),
        ),

        // Divider
        const SliverToBoxAdapter(
          child: Padding(
            padding: EdgeInsets.symmetric(vertical: 16),
            child: Divider(color: AppTheme.surfaceVariant, height: 1),
          ),
        ),

        // All sounds header
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
            child: Text(
              'All Sounds',
              style: GoogleFonts.manrope(
                fontSize: 16,
                fontWeight: FontWeight.w800,
                color: Colors.white,
              ),
            ),
          ),
        ),

        // All sounds list
        _isLoadingAll
            ? const SliverFillRemaining(
                child: Center(
                  child: CircularProgressIndicator(color: AppTheme.primary),
                ),
              )
            : _allSounds.isEmpty
                ? SliverFillRemaining(
                    child: Center(
                      child: Text(
                        'No sounds available',
                        style: GoogleFonts.manrope(
                          fontSize: 14,
                          color: AppTheme.textMuted,
                        ),
                      ),
                    ),
                  )
                : SliverList(
                    delegate: SliverChildBuilderDelegate(
                      (ctx, i) => _buildSoundItem(_allSounds[i]),
                      childCount: _allSounds.length,
                    ),
                  ),

        // Bottom padding
        const SliverToBoxAdapter(child: SizedBox(height: 100)),
      ],
    );
  }

  Widget _buildSoundsList(List<Map<String, dynamic>> sounds, bool isLoading) {
    if (isLoading) {
      return const Center(
        child: CircularProgressIndicator(color: AppTheme.primary),
      );
    }
    if (sounds.isEmpty) {
      return Center(
        child: Text(
          'No sounds found',
          style: GoogleFonts.manrope(fontSize: 14, color: AppTheme.textMuted),
        ),
      );
    }
    return ListView.builder(
      padding: const EdgeInsets.only(bottom: 100),
      itemCount: sounds.length,
      itemBuilder: (ctx, i) => _buildSoundItem(sounds[i]),
    );
  }

  // ── Trending item (horizontal card) ───────────────────────────────────────

  Widget _buildTrendingItem(Map<String, dynamic> sound) {
    final soundId = _getSoundId(sound);
    final isSelected = _getSoundId(_selectedSound ?? {}) == soundId;
    final title = sound['title'] as String? ?? 'Untitled';

    return GestureDetector(
      onTap: () => _selectSound(sound),
      child: Container(
        width: 160,
        margin: const EdgeInsets.only(right: 10),
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: isSelected ? AppTheme.primary.withAlpha(30) : AppTheme.surface,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(
            color:
                isSelected ? AppTheme.primary : AppTheme.muted.withAlpha(60),
            width: isSelected ? 1.5 : 1,
          ),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Row(
              children: [
                const Icon(Icons.music_note_rounded,
                    color: AppTheme.primary, size: 16),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    title,
                    style: GoogleFonts.manrope(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      color: Colors.white,
                    ),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Row(
              children: [
                Text(
                  _formatDuration(sound['duration']),
                  style: GoogleFonts.manrope(
                    fontSize: 11,
                    color: AppTheme.textMuted,
                  ),
                ),
                const SizedBox(width: 8),
                const Icon(Icons.play_arrow_rounded,
                    color: AppTheme.textMuted, size: 12),
                const SizedBox(width: 2),
                Text(
                  _formatUsedCount(
                      sound['used_count'] ?? sound['usedCount']),
                  style: GoogleFonts.manrope(
                    fontSize: 11,
                    color: AppTheme.textMuted,
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  // ── Sound list item ───────────────────────────────────────────────────────

  Widget _buildSoundItem(Map<String, dynamic> sound) {
    final soundId = _getSoundId(sound);
    final isSelected = _getSoundId(_selectedSound ?? {}) == soundId;
    final isCurrentlyPlaying = _playingSoundId == soundId && _isPlaying;
    final title = sound['title'] as String? ?? 'Untitled';
    final creator = sound['creator_name'] as String? ??
        sound['creatorName'] as String? ??
        'Unknown';
    final duration = _formatDuration(sound['duration']);
    final usedCount =
        _formatUsedCount(sound['used_count'] ?? sound['usedCount']);

    return GestureDetector(
      onTap: () => _selectSound(sound),
      child: Container(
        margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color:
              isSelected ? AppTheme.primary.withAlpha(20) : AppTheme.surface,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(
            color: isSelected ? AppTheme.primary : Colors.transparent,
            width: isSelected ? 1.5 : 0,
          ),
        ),
        child: Row(
          children: [
            // Play/pause button
            GestureDetector(
              onTap: () => _togglePlayback(sound),
              child: Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  gradient:
                      isCurrentlyPlaying ? AppTheme.primaryGradient : null,
                  color:
                      isCurrentlyPlaying ? null : AppTheme.surfaceVariant,
                  shape: BoxShape.circle,
                ),
                child: Icon(
                  isCurrentlyPlaying
                      ? Icons.pause_rounded
                      : Icons.play_arrow_rounded,
                  color: Colors.white,
                  size: 22,
                ),
              ),
            ),
            const SizedBox(width: 12),

            // Title and creator
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: GoogleFonts.manrope(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: Colors.white,
                    ),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  const SizedBox(height: 3),
                  Text(
                    creator,
                    style: GoogleFonts.manrope(
                      fontSize: 12,
                      color: AppTheme.textSecondary,
                    ),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                ],
              ),
            ),

            // Duration and used count
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  duration,
                  style: GoogleFonts.manrope(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: AppTheme.textSecondary,
                  ),
                ),
                const SizedBox(height: 3),
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.video_library_rounded,
                        color: AppTheme.textMuted, size: 12),
                    const SizedBox(width: 3),
                    Text(
                      usedCount,
                      style: GoogleFonts.manrope(
                        fontSize: 11,
                        color: AppTheme.textMuted,
                      ),
                    ),
                  ],
                ),
              ],
            ),

            // Selection indicator
            if (isSelected) ...[
              const SizedBox(width: 10),
              const Icon(Icons.check_circle_rounded,
                  color: AppTheme.primary, size: 22),
            ],
          ],
        ),
      ),
    );
  }

  // ── Confirm bar ───────────────────────────────────────────────────────────

  Widget _buildConfirmBar() {
    final title = _selectedSound?['title'] as String? ?? 'Untitled';
    return Container(
      padding: EdgeInsets.fromLTRB(
        16,
        12,
        16,
        12 + MediaQuery.of(context).padding.bottom,
      ),
      decoration: const BoxDecoration(
        color: AppTheme.surface,
        border: Border(
          top: BorderSide(color: AppTheme.surfaceVariant, width: 1),
        ),
      ),
      child: Row(
        children: [
          const Icon(Icons.music_note_rounded,
              color: AppTheme.primary, size: 18),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              title,
              style: GoogleFonts.manrope(
                fontSize: 14,
                fontWeight: FontWeight.w600,
                color: Colors.white,
              ),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
          ),
          const SizedBox(width: 12),
          GestureDetector(
            onTap: _confirmSelection,
            child: Container(
              padding:
                  const EdgeInsets.symmetric(horizontal: 24, vertical: 10),
              decoration: BoxDecoration(
                gradient: AppTheme.primaryGradient,
                borderRadius: BorderRadius.circular(20),
              ),
              child: Text(
                'Use Sound',
                style: GoogleFonts.manrope(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                  color: Colors.white,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
