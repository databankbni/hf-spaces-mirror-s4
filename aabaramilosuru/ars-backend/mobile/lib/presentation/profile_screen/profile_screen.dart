import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';

import '../../models/user_model.dart';
import '../../models/video_model.dart';
import '../../services/api_service.dart';
import '../../services/auth_service.dart';
import '../../services/profile_cache_service.dart';
import '../../services/upload_progress_service.dart';
import '../../theme/app_theme.dart';
import '../../widgets/ars_loading.dart';
import '../settings_screen/settings_screen.dart';
import '../analytics/creator_analytics_screen.dart';
import './widgets/profile_action_buttons_widget.dart';
import './widgets/profile_content_tabs_widget.dart';
import './widgets/profile_header_widget.dart';
import './widgets/profile_stats_widget.dart';

class ProfileScreen extends StatefulWidget {
  final String? username; // null = own profile

  const ProfileScreen({super.key, this.username});

  @override
  State<ProfileScreen> createState() => ProfileScreenState();
}

class ProfileScreenState extends State<ProfileScreen>
    with TickerProviderStateMixin {
  late TabController _tabController;
  UserModel? _user;
  List<VideoModel> _videos = [];
  List<VideoModel> _likedVideos = [];
  List<VideoModel> _savedVideos = [];
  bool _isLoading = true;
  bool _isLoadingLiked = false;
  bool _isLoadingSaved = false;
  bool _isOwnProfile = true;
  String? _lastUserId; // track user changes for refresh

  // Staggered entry animations
  late AnimationController _entryAnimController;
  late Animation<double> _headerFadeAnim;
  late Animation<Offset> _headerSlideAnim;
  late Animation<double> _statsFadeAnim;
  late Animation<Offset> _statsSlideAnim;
  late Animation<double> _actionsFadeAnim;
  late Animation<Offset> _actionsSlideAnim;
  late Animation<double> _contentFadeAnim;

  // Mock data for own profile when not logged in
  final Map<String, dynamic> _mockProfile = {
    'displayName': 'Roshan Shrestha',
    'username': 'roshan_britisharmy',
    'avatarUrl':
        'https://images.pexels.com/photos/1043471/pexels-photo-1043471.jpeg',
    'bio': 'Content creator from Nepal 🇳🇵',
    'followersCount': 1,
    'followingCount': 1,
    'likesCount': 0,
    'videosCount': 0,
  };

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 3, vsync: this);

    // Entry animation controller with staggered elements
    _entryAnimController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 500),
    );

    _headerFadeAnim = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(parent: _entryAnimController, curve: Curves.easeOutCubic),
    );
    _headerSlideAnim = Tween<Offset>(
      begin: const Offset(0, 0.08),
      end: Offset.zero,
    ).animate(CurvedAnimation(parent: _entryAnimController, curve: Curves.easeOutCubic));

    _statsFadeAnim = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(
        parent: _entryAnimController,
        curve: Curves.easeOutCubic,
      ),
    );
    _statsSlideAnim = Tween<Offset>(
      begin: const Offset(0, 0.06),
      end: Offset.zero,
    ).animate(CurvedAnimation(parent: _entryAnimController, curve: Curves.easeOutCubic));

    _actionsFadeAnim = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(parent: _entryAnimController, curve: Curves.easeOutCubic),
    );
    _actionsSlideAnim = Tween<Offset>(
      begin: const Offset(0, 0.04),
      end: Offset.zero,
    ).animate(CurvedAnimation(parent: _entryAnimController, curve: Curves.easeOutCubic));

    _contentFadeAnim = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(parent: _entryAnimController, curve: Curves.easeOutCubic),
    );

    _loadProfile();
    UploadProgressService.instance.uploadCompletedCount.addListener(_onUploadCompleted);

    // Trigger entry animation after build
    Future.delayed(const Duration(milliseconds: 50), () {
      if (mounted) _entryAnimController.forward();
    });
  }

  @override
  void dispose() {
    UploadProgressService.instance.uploadCompletedCount.removeListener(_onUploadCompleted);
    _tabController.dispose();
    _entryAnimController.dispose();
    super.dispose();
  }

  void _onUploadCompleted() {
    if (!mounted) return;
    ProfileCacheService().clearCache();
    _loadProfile();
  }

  /// Called by AppShell when switching to the profile tab.
  /// Refreshes liked and saved videos so they reflect recent actions.
  /// Also detects user changes (login/logout/switch) and reloads the full profile.
  void refreshLikedAndSaved() {
    if (!mounted) return;
    final currentUserId = AuthService().currentUser?.id;
    if (_isOwnProfile && currentUserId != null && currentUserId != _lastUserId) {
      // User changed — reload everything
      _loadProfile();
      return;
    }
    _loadLikedVideos();
    _loadSavedVideos();

    // Re-trigger entry animation on revisit
    _entryAnimController.forward(from: 0);
  }

  Future<void> _loadProfile() async {
    setState(() => _isLoading = true);

    final authService = AuthService();
    final currentUser = authService.currentUser;
    final isLoggedIn = authService.isLoggedIn;

    // Determine if own profile
    _isOwnProfile =
        widget.username == null || widget.username == currentUser?.username;

    // Load from cache first for instant display
    if (_isOwnProfile) {
      final cache = ProfileCacheService();
      final cachedProfile = cache.loadCachedProfile();
      final cachedVideos = cache.loadCachedVideos();
      if (cachedProfile != null || cachedVideos.isNotEmpty) {
        _user = cachedProfile ?? currentUser;
        _videos = cachedVideos;
        if (mounted) setState(() => _isLoading = false);
        // Trigger entry animation
        _entryAnimController.forward(from: 0);
      }
    }

    try {
      if (currentUser != null && isLoggedIn) {
        _user = currentUser;
        _lastUserId = currentUser.id;
        final userId = currentUser.id;
        _videos = await ApiService.instance
            .getUserVideosById(userId)
            .timeout(const Duration(seconds: 10), onTimeout: () {
              debugPrint('Profile videos fetch timed out');
              return [];
            });

        if (_isOwnProfile) {
          final cache = ProfileCacheService();
          cache.saveProfile({
            'id': currentUser.id,
            'username': currentUser.username,
            'displayName': currentUser.displayName,
            'avatarUrl': currentUser.avatarUrl,
            'bio': currentUser.bio,
            'followersCount': currentUser.followersCount,
            'followingCount': currentUser.followingCount,
            'likesCount': currentUser.likesCount,
            'videosCount': currentUser.videosCount,
            'isVerified': currentUser.isVerified,
          });
          cache.saveVideos(_videos.map((v) => {
            'id': v.id,
            'userId': v.userId,
            'username': v.username,
            'displayName': v.displayName,
            'avatarUrl': v.avatarUrl,
            'videoUrl': v.videoUrl,
            'thumbnailUrl': v.thumbnailUrl,
            'description': v.description,
            'soundName': v.soundName,
            'likesCount': v.likesCount,
            'commentsCount': v.commentsCount,
            'sharesCount': v.sharesCount,
            'viewsCount': v.viewsCount,
            'privacy': v.privacy,
            'createdAt': v.createdAt?.toIso8601String(),
          }).toList());
        }

        if (_isOwnProfile && isLoggedIn) {
          _loadLikedVideos();
          _loadSavedVideos();
        }
      } else if (widget.username != null && widget.username!.isNotEmpty) {
        final targetUsername = widget.username!;
        try {
          _user = await ApiService.instance
              .getUserById(targetUsername)
              .timeout(const Duration(seconds: 10));
        } catch (_) {
          debugPrint('Profile user fetch timed out or failed');
          _user = null;
        }
        if (_user?.id != null) {
          _videos = await ApiService.instance
              .getUserVideosById(_user!.id)
              .timeout(const Duration(seconds: 10), onTimeout: () {
              debugPrint('Profile videos fetch timed out');
                return [];
              });
        }
      } else {
        _user = null;
        _videos = [];
      }
    } catch (e) {
      debugPrint('Profile load error: $e');
      if (_videos.isEmpty) _videos = [];
    }

    if (mounted) {
      setState(() => _isLoading = false);
      _entryAnimController.forward(from: 0);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.background,
      body: _isLoading
          ? const ArsProfileSkeleton()
          : NestedScrollView(
              headerSliverBuilder: (context, innerBoxIsScrolled) => [
                SliverAppBar(
                  backgroundColor: AppTheme.background,
                  pinned: false,
                  floating: false,
                  elevation: 0,
                  leading: widget.username != null
                      ? IconButton(
                          icon: const Icon(
                            Icons.arrow_back_ios_new_rounded,
                            color: Colors.white,
                            size: 18,
                          ),
                          onPressed: () => Navigator.pop(context),
                        )
                      : null,
                  actions: [
                    if (_isOwnProfile) ...[
                      IconButton(
                        icon: const Icon(
                          Icons.analytics_rounded,
                          color: Colors.white70,
                          size: 20,
                        ),
                        onPressed: () => Navigator.push(
                          context,
                          MaterialPageRoute(
                            builder: (_) => const CreatorAnalyticsScreen(),
                          ),
                        ),
                      ),
                      IconButton(
                        icon: const Icon(
                          Icons.menu_rounded,
                          color: Colors.white,
                        ),
                        onPressed: () => Navigator.push(
                          context,
                          MaterialPageRoute(
                            builder: (_) => const SettingsScreen(),
                          ),
                        ),
                      ),
                    ],
                    if (!_isOwnProfile)
                      IconButton(
                        icon: const Icon(
                          Icons.more_vert_rounded,
                          color: Colors.white,
                        ),
                        onPressed: () {},
                      ),
                  ],
                ),
                SliverToBoxAdapter(
                  child: FadeTransition(
                    opacity: _headerFadeAnim,
                    child: SlideTransition(
                      position: _headerSlideAnim,
                      child: Column(
                        children: [
                          ProfileHeaderWidget(
                            user: _user,
                            mockProfile: _isOwnProfile && _user == null
                                ? _mockProfile
                                : null,
                          ),
                          const SizedBox(height: 16),
                          FadeTransition(
                            opacity: _statsFadeAnim,
                            child: SlideTransition(
                              position: _statsSlideAnim,
                              child: ProfileStatsWidget(
                                user: _user,
                                mockProfile: _isOwnProfile && _user == null
                                    ? _mockProfile
                                    : null,
                              ),
                            ),
                          ),
                          const SizedBox(height: 16),
                          FadeTransition(
                            opacity: _actionsFadeAnim,
                            child: SlideTransition(
                              position: _actionsSlideAnim,
                              child: ProfileActionButtonsWidget(
                                user: _user,
                                isOwnProfile: _isOwnProfile,
                                onFollow: _handleFollow,
                                onEditProfile: _isOwnProfile ? _openEditProfile : null,
                              ),
                            ),
                          ),
                          const SizedBox(height: 8),
                        ],
                      ),
                    ),
                  ),
                ),
                SliverPersistentHeader(
                  pinned: true,
                  delegate: _TabBarDelegate(
                    Container(
                      color: AppTheme.background,
                      padding: const EdgeInsets.only(top: 4),
                      child: TabBar(
                        controller: _tabController,
                        indicator: const _NepalTabIndicator(),
                        indicatorSize: TabBarIndicatorSize.tab,
                        labelColor: Colors.white,
                        unselectedLabelColor: AppTheme.textMuted,
                        tabs: [
                          const Tab(icon: Icon(Icons.grid_on_rounded, size: 20)),
                          const Tab(
                            icon: Icon(Icons.favorite_border_rounded, size: 20),
                          ),
                          Tab(icon: Icon(
                            _isOwnProfile
                                ? Icons.bookmark_border_rounded
                                : Icons.lock_outline_rounded,
                            size: 20,
                          )),
                        ],
                      ),
                    ),
                  ),
                ),
              ],
              body: FadeTransition(
                opacity: _contentFadeAnim,
                child: ProfileContentTabsWidget(
                  tabController: _tabController,
                  videos: _videos,
                  isOwnProfile: _isOwnProfile,
                  likedVideos: _likedVideos,
                  savedVideos: _savedVideos,
                  isLoadingLiked: _isLoadingLiked,
                  isLoadingSaved: _isLoadingSaved,
                ),
              ),
            ),
    );
  }

  Future<void> _handleFollow() async {
    if (_user == null) return;
    setState(() => _user = _user!.copyWith(isFollowing: !_user!.isFollowing));
    try {
      await ApiService.instance.followUser(_user!.id);
    } catch (_) {
      if (mounted) {
        setState(
          () => _user = _user!.copyWith(isFollowing: !_user!.isFollowing),
        );
      }
    }
  }

  void _openEditProfile() {
    final user = _user ?? AuthService().currentUser;
    if (user == null) return;

    final displayNameCtrl = TextEditingController(text: user.displayName);
    final bioCtrl = TextEditingController(text: user.bio ?? '');
    final websiteCtrl = TextEditingController(text: user.website ?? '');

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) {
        bool isSaving = false;

        return StatefulBuilder(
          builder: (ctx, setSheetState) {
            final hasChanges =
                displayNameCtrl.text != (user.displayName) ||
                bioCtrl.text != (user.bio ?? '') ||
                websiteCtrl.text != (user.website ?? '');

            return Container(
              height: MediaQuery.of(ctx).size.height * 0.75,
              decoration: const BoxDecoration(
                color: Color(0xFF161616),
                borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
              ),
              child: Column(
                children: [
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
                    child: Row(
                      children: [
                        GestureDetector(
                          onTap: () => Navigator.pop(ctx),
                          child: Text(
                            'Cancel',
                            style: GoogleFonts.manrope(
                              fontSize: 15,
                              color: AppTheme.textSecondary,
                            ),
                          ),
                        ),
                        const Spacer(),
                        Text(
                          'Edit Profile',
                          style: GoogleFonts.manrope(
                            fontSize: 16,
                            fontWeight: FontWeight.w700,
                            color: Colors.white,
                          ),
                        ),
                        const Spacer(),
                        GestureDetector(
                          onTap: hasChanges && !isSaving
                              ? () async {
                                  setSheetState(() => isSaving = true);
                                  try {
                                    final updates = <String, dynamic>{};
                                    final name = displayNameCtrl.text.trim();
                                    if (name.isNotEmpty && name != user.displayName) {
                                      updates['display_name'] = name;
                                    }
                                    final bio = bioCtrl.text.trim();
                                    if (bio != (user.bio ?? '')) {
                                      updates['bio'] = bio;
                                    }
                                    final website = websiteCtrl.text.trim();
                                    if (website != (user.website ?? '')) {
                                      updates['website'] = website;
                                    }
                                    if (updates.isNotEmpty) {
                                      await AuthService().updateProfile(updates);
                                      _loadProfile();
                                    }
                                    if (ctx.mounted) Navigator.pop(ctx);
                                  } catch (_) {
                                    setSheetState(() => isSaving = false);
                                  }
                                }
                              : null,
                          child: isSaving
                              ? const SizedBox(
                                  width: 20,
                                  height: 20,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                    color: AppTheme.primary,
                                  ),
                                )
                              : Text(
                                  'Save',
                                  style: GoogleFonts.manrope(
                                    fontSize: 15,
                                    fontWeight: FontWeight.w700,
                                    color: hasChanges
                                        ? AppTheme.primary
                                        : AppTheme.textMuted,
                                  ),
                                ),
                        ),
                      ],
                    ),
                  ),
                  const Divider(color: Color(0xFF222222), height: 1),
                  Expanded(
                    child: ListView(
                      padding: const EdgeInsets.all(20),
                      children: [
                        Center(
                          child: Stack(
                            children: [
                              Container(
                                width: 80,
                                height: 80,
                                decoration: BoxDecoration(
                                  shape: BoxShape.circle,
                                  gradient: AppTheme.avatarRingGradient,
                                ),
                                child: Padding(
                                  padding: const EdgeInsets.all(2),
                                  child: ClipOval(
                                    child: user.avatarUrl != null
                                        ? Image.network(user.avatarUrl!, fit: BoxFit.cover,
                                            errorBuilder: (_, __, ___) =>
                                                _buildAvatarPlaceholder(user))
                                        : _buildAvatarPlaceholder(user),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 6),
                        Center(
                          child: Text(
                            '@${user.username}',
                            style: GoogleFonts.manrope(
                              fontSize: 13,
                              color: AppTheme.textSecondary,
                            ),
                          ),
                        ),
                        const SizedBox(height: 24),
                        _buildEditField(
                          label: 'Display Name',
                          controller: displayNameCtrl,
                          hint: 'Your display name',
                          maxLength: 50,
                          onChanged: (_) => setSheetState(() {}),
                        ),
                        const SizedBox(height: 18),
                        _buildEditField(
                          label: 'Bio',
                          controller: bioCtrl,
                          hint: 'Tell people about yourself',
                          maxLines: 3,
                          maxLength: 200,
                          onChanged: (_) => setSheetState(() {}),
                        ),
                        const SizedBox(height: 18),
                        _buildEditField(
                          label: 'Website',
                          controller: websiteCtrl,
                          hint: 'your-website.com',
                          maxLength: 100,
                          prefixText: 'https://',
                          onChanged: (_) => setSheetState(() {}),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            );
          },
        );
      },
    );
  }

  Widget _buildAvatarPlaceholder(dynamic user) {
    return Container(
      color: AppTheme.surface,
      child: Center(
        child: Text(
          (user.displayName.isNotEmpty ? user.displayName : '?')[0].toUpperCase(),
          style: GoogleFonts.manrope(
            fontSize: 30,
            fontWeight: FontWeight.w800,
            color: AppTheme.inactive,
          ),
        ),
      ),
    );
  }

  Widget _buildEditField({
    required String label,
    required TextEditingController controller,
    required String hint,
    int maxLines = 1,
    int maxLength = 50,
    String? prefixText,
    void Function(String)? onChanged,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: GoogleFonts.manrope(
            fontSize: 12,
            fontWeight: FontWeight.w700,
            color: AppTheme.textSecondary,
            letterSpacing: 0.5,
          ),
        ),
        const SizedBox(height: 8),
        Container(
          decoration: BoxDecoration(
            color: const Color(0xFF0D0D0D),
            borderRadius: BorderRadius.circular(12),
            border: Border.all(
              color: const Color(0xFF222222),
              width: 1,
            ),
          ),
          child: TextField(
            controller: controller,
            maxLines: maxLines,
            maxLength: maxLength,
            maxLengthEnforcement: MaxLengthEnforcement.enforced,
            buildCounter: (_, {required currentLength, required isFocused, maxLength}) => null,
            onChanged: onChanged,
            style: GoogleFonts.manrope(
              fontSize: 15,
              color: Colors.white,
              height: 1.4,
            ),
            decoration: InputDecoration(
              hintText: hint,
              hintStyle: GoogleFonts.manrope(
                fontSize: 15,
                color: AppTheme.textMuted,
              ),
              prefixText: prefixText,
              prefixStyle: GoogleFonts.manrope(
                fontSize: 15,
                color: AppTheme.textMuted,
              ),
              contentPadding: const EdgeInsets.all(16),
              border: InputBorder.none,
            ),
          ),
        ),
      ],
    );
  }

  Future<void> _loadLikedVideos() async {
    if (_user == null || _user!.id.isEmpty) return;
    if (_isLoadingLiked) return;
    setState(() => _isLoadingLiked = true);
    try {
      final liked = await ApiService.instance
          .getUserLikedVideos(_user!.id)
          .timeout(const Duration(seconds: 10), onTimeout: () {
            debugPrint('Liked videos fetch timed out');
            return [];
          });
      if (mounted) {
        setState(() {
          _likedVideos = liked;
          _isLoadingLiked = false;
        });
      }
    } catch (e) {
      debugPrint('Load liked videos error: $e');
      if (mounted) setState(() => _isLoadingLiked = false);
    }
  }

  Future<void> _loadSavedVideos() async {
    if (_user == null || _user!.id.isEmpty) return;
    if (_isLoadingSaved) return;
    setState(() => _isLoadingSaved = true);
    try {
      final saved = await ApiService.instance
          .getUserSavedVideos(_user!.id)
          .timeout(const Duration(seconds: 10), onTimeout: () {
            debugPrint('Saved videos fetch timed out');
            return [];
          });
      if (mounted) {
        setState(() {
          _savedVideos = saved;
          _isLoadingSaved = false;
        });
      }
    } catch (e) {
      debugPrint('Load saved videos error: $e');
      if (mounted) setState(() => _isLoadingSaved = false);
    }
  }
}

/// Custom TabBar indicator with Nepal flag gradient.
class _NepalTabIndicator extends Decoration {
  const _NepalTabIndicator();

  @override
  BoxPainter createBoxPainter([VoidCallback? onChanged]) {
    return _NepalTabIndicatorPainter();
  }
}

class _NepalTabIndicatorPainter extends BoxPainter {
  @override
  void paint(Canvas canvas, Offset offset, ImageConfiguration cfg) {
    final rect = offset & cfg.size!;
    final paint = Paint()
      ..shader = const LinearGradient(
        colors: [AppTheme.primaryLight, AppTheme.blueAccentLight, AppTheme.primary],
        begin: Alignment.centerLeft,
        end: Alignment.centerRight,
      ).createShader(rect)
      ..style = PaintingStyle.fill;
    final rrect = RRect.fromRectAndCorners(
      Rect.fromLTWH(
        rect.left + rect.width * 0.1,
        rect.bottom - 3,
        rect.width * 0.8,
        2.5,
      ),
      topLeft: const Radius.circular(4),
      topRight: const Radius.circular(4),
      bottomLeft: const Radius.circular(4),
      bottomRight: const Radius.circular(4),
    );
    canvas.drawRRect(rrect, paint);

    final glowPaint = Paint()
      ..shader = LinearGradient(
        colors: [
          AppTheme.primaryLight.withAlpha(80),
          Colors.transparent,
        ],
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
      ).createShader(
        Rect.fromLTWH(rect.left, rect.bottom, rect.width, 10),
      );
    canvas.drawRect(
      Rect.fromLTWH(rect.left + rect.width * 0.15, rect.bottom, rect.width * 0.7, 8),
      glowPaint,
    );
  }
}

class _TabBarDelegate extends SliverPersistentHeaderDelegate {
  final Widget tabBar;
  _TabBarDelegate(this.tabBar);

  @override
  double get minExtent => 48.0 + 4;
  @override
  double get maxExtent => 48.0 + 4;

  @override
  Widget build(
    BuildContext context,
    double shrinkOffset,
    bool overlapsContent,
  ) {
    return Container(color: AppTheme.background, child: tabBar);
  }

  @override
  bool shouldRebuild(_TabBarDelegate oldDelegate) => false;
}
