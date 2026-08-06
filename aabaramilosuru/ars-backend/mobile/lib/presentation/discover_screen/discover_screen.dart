import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:cached_network_image/cached_network_image.dart';
import '../../theme/app_theme.dart';
import '../../services/api_service.dart';
import '../../models/video_model.dart';
import '../../models/user_model.dart';
import 'widgets/discover_category_chips_widget.dart';
import 'widgets/discover_trending_grid_widget.dart';

class DiscoverScreen extends StatefulWidget {
  const DiscoverScreen({super.key});

  @override
  State<DiscoverScreen> createState() => _DiscoverScreenState();
}

class _DiscoverScreenState extends State<DiscoverScreen>
    with TickerProviderStateMixin {
  late TabController _searchTabController;
  final TextEditingController _searchController = TextEditingController();
  bool _isSearching = false;
  String _searchQuery = '';
  bool _isLoadingSearch = false;

  // Entry animation controller
  late AnimationController _entryAnimController;

  List<VideoModel> _searchVideos = [];
  List<UserModel> _searchUsers = [];
  List<String> _searchHashtags = [];

  int _selectedCategoryIndex = 0;

  final List<Map<String, String>> _categories = [
    {'label': 'All', 'emoji': ''},
    {'label': 'Nepal Viral', 'emoji': '🇳🇵'},
    {'label': 'Comedy', 'emoji': '😂'},
    {'label': 'Music', 'emoji': '🎵'},
    {'label': 'Dance', 'emoji': '💃'},
    {'label': 'Food', 'emoji': '🍜'},
    {'label': 'Travel', 'emoji': '✈️'},
  ];

  final List<String> _recentSearches = [
    'nepal dance',
    'kathmandu vlog',
    'dal bhat recipe',
    'everest trek',
  ];

  List<Map<String, dynamic>> _trendingHashtags = [];
  List<Map<String, dynamic>> _trendingVideos = [];

  @override
  void initState() {
    super.initState();
    _searchTabController = TabController(length: 3, vsync: this);

    _entryAnimController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 400),
    );

    Future.delayed(const Duration(milliseconds: 50), () {
      if (mounted) _entryAnimController.forward();
    });

    // Fetch discover data from API
    _loadDiscoverData();
  }

  Future<void> _loadDiscoverData() async {
    try {
      final discover = await ApiService.instance.getDiscover();
      if (!mounted) return;
      // The API returns { success, data: { hashtags, videos, users } }.
      final data = discover['data'] as Map<String, dynamic>? ?? discover;
      setState(() {
        _trendingHashtags = (data['hashtags'] as List<dynamic>? ?? [])
            .cast<Map<String, dynamic>>();
        _trendingVideos = (data['videos'] as List<dynamic>? ?? [])
            .cast<Map<String, dynamic>>();
      });
    } catch (_) {
      if (mounted) setState(() {});
    }
  }

  @override
  void dispose() {
    _searchTabController.dispose();
    _searchController.dispose();
    _entryAnimController.dispose();
    super.dispose();
  }

  Future<void> _performSearch(String query) async {
    if (query.trim().isEmpty) return;
    setState(() {
      _isLoadingSearch = true;
      _searchQuery = query;
    });
    try {
      final results = await ApiService.instance.search(query);
      if (mounted) {
        setState(() {
          _searchVideos = (results['videos'] as List<dynamic>? ?? [])
              .map((v) => VideoModel.fromJson(v as Map<String, dynamic>))
              .toList();
          _searchUsers = (results['users'] as List<dynamic>? ?? [])
              .map((u) => UserModel.fromJson(u as Map<String, dynamic>))
              .toList();
          _searchHashtags = (results['hashtags'] as List<dynamic>? ?? [])
              .map((h) => h.toString())
              .toList();
          _isLoadingSearch = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _isLoadingSearch = false);
    }
  }

  String _formatCount(int count) {
    if (count >= 1000000) return '${(count / 1000000).toStringAsFixed(1)}M';
    if (count >= 1000) return '${(count / 1000).toStringAsFixed(1)}K';
    return count.toString();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.background,
      body: SafeArea(
        bottom: false,
        child: Column(
          children: [
            // Search bar
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 12),
              child: Row(
                children: [
                  if (_isSearching)
                    GestureDetector(
                      onTap: () {
                        setState(() {
                          _isSearching = false;
                          _searchQuery = '';
                        });
                        _searchController.clear();
                        FocusScope.of(context).unfocus();
                      },
                      child: const Padding(
                        padding: EdgeInsets.only(right: 12),
                        child: Icon(
                          Icons.arrow_back_ios_new_rounded,
                          color: Colors.white,
                          size: 18,
                        ),
                      ),
                    ),
                  Expanded(
                    child: Container(
                      height: 44,
                      decoration: BoxDecoration(
                        color: AppTheme.surfaceVariant,
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: TextField(
                        controller: _searchController,
                        style: GoogleFonts.manrope(
                          fontSize: 14,
                          color: Colors.white,
                        ),
                        onTap: () => setState(() => _isSearching = true),
                        onSubmitted: _performSearch,
                        decoration: InputDecoration(
                          hintText: 'Search videos, users, hashtags...',
                          prefixIcon: const Icon(
                            Icons.search_rounded,
                            color: AppTheme.textMuted,
                            size: 20,
                          ),
                          suffixIcon: _searchController.text.isNotEmpty
                              ? GestureDetector(
                                  onTap: () {
                                    _searchController.clear();
                                    setState(() => _searchQuery = '');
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
                          contentPadding: const EdgeInsets.symmetric(
                            vertical: 12,
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
            // Content
            Expanded(
              child: _isSearching && _searchQuery.isNotEmpty
                  ? _SearchResults(
                      tabController: _searchTabController,
                      videos: _searchVideos,
                      users: _searchUsers,
                      hashtags: _searchHashtags,
                      isLoading: _isLoadingSearch,
                      formatCount: _formatCount,
                    )
                  : _isSearching
                  ? _RecentSearches(
                      searches: _recentSearches,
                      onTap: (s) {
                        _searchController.text = s;
                        _performSearch(s);
                      },
                    )
                  : _DiscoverHome(
                      entryAnimController: _entryAnimController,
                      categories: _categories,
                      selectedIndex: _selectedCategoryIndex,
                      onCategorySelected: (i) =>
                          setState(() => _selectedCategoryIndex = i),
                      trendingHashtags: _trendingHashtags,
                      trendingVideos: _trendingVideos,
                      formatCount: _formatCount,
                    ),
            ),
          ],
        ),
      ),
    );
  }
}

class _DiscoverHome extends StatelessWidget {
  final AnimationController entryAnimController;
  final List<Map<String, String>> categories;
  final int selectedIndex;
  final void Function(int) onCategorySelected;
  final List<Map<String, dynamic>> trendingHashtags;
  final List<Map<String, dynamic>> trendingVideos;
  final String Function(int) formatCount;

  const _DiscoverHome({
    required this.entryAnimController,
    required this.categories,
    required this.selectedIndex,
    required this.onCategorySelected,
    required this.trendingHashtags,
    required this.trendingVideos,
    required this.formatCount,
  });

  static const List<List<Color>> _hashtagGradients = [
    [Color(0xFFDC143C), Color(0xFFFF4500)],
    [Color(0xFF003893), Color(0xFF2E5CB8)],
    [Color(0xFFFFD700), Color(0xFFFF8C00)],
    [Color(0xFF7B68EE), Color(0xFF00C8FF)],
    [Color(0xFFFF6B35), Color(0xFFE040FB)],
    [Color(0xFF00C853), Color(0xFF00E5FF)],
    [Color(0xFFDC143C), Color(0xFF7B68EE)],
    [Color(0xFFFF4500), Color(0xFFFFD700)],
  ];

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Category chips
          FadeTransition(
            opacity: Tween<double>(begin: 0.0, end: 1.0).animate(
              CurvedAnimation(parent: entryAnimController, curve: const Interval(0.15, 0.45, curve: Curves.easeOutCubic)),
            ),
            child: Padding(
              padding: const EdgeInsets.only(bottom: 20),
              child: DiscoverCategoryChipsWidget(
                categories: categories,
                selectedIndex: selectedIndex,
                onSelected: onCategorySelected,
              ),
            ),
          ),

          // Trending Hashtags
          FadeTransition(
            opacity: Tween<double>(begin: 0.0, end: 1.0).animate(
              CurvedAnimation(parent: entryAnimController, curve: const Interval(0.3, 0.6, curve: Curves.easeOutCubic)),
            ),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Row(
                children: [
                  Container(
                    width: 3,
                    height: 20,
                    decoration: BoxDecoration(
                      gradient: const LinearGradient(
                        colors: [AppTheme.primary, AppTheme.primaryLight],
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                      ),
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Icon(
                    Icons.local_fire_department_rounded,
                    color: AppTheme.primaryLight,
                    size: 18,
                  ),
                  const SizedBox(width: 6),
                  Text(
                    'Trending Hashtags',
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
          const SizedBox(height: 12),
          // Trending hashtags with staggered animation
          SizedBox(
            height: 56,
            child: ListView.builder(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 16),
              itemCount: trendingHashtags.length,
              itemBuilder: (ctx, i) {
                final tag = trendingHashtags[i];
                final gradientColors =
                    _hashtagGradients[i % _hashtagGradients.length];
                return FadeTransition(
                  opacity: Tween<double>(begin: 0.0, end: 1.0).animate(
                    CurvedAnimation(
                      parent: entryAnimController,
                      curve: Interval(0.35 + i * 0.04, 0.65 + i * 0.04, curve: Curves.easeOutCubic),
                    ),
                  ),
                  child: SlideTransition(
                    position: Tween<Offset>(begin: const Offset(0.1, 0), end: Offset.zero).animate(
                      CurvedAnimation(
                        parent: entryAnimController,
                        curve: Interval(0.35 + i * 0.04, 0.65 + i * 0.04, curve: Curves.easeOutCubic),
                      ),
                    ),
                    child: Container(
                      margin: const EdgeInsets.only(right: 10),
                      padding: const EdgeInsets.symmetric(
                        horizontal: 16, vertical: 0,
                      ),
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          colors: gradientColors,
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                        ),
                        borderRadius: BorderRadius.circular(28),
                        boxShadow: [
                          BoxShadow(
                            color: gradientColors.first.withAlpha(60),
                            blurRadius: 8,
                            spreadRadius: 0,
                          ),
                        ],
                      ),
                      child: Row(
                        children: [
                          Icon(
                            Icons.tag_rounded,
                            color: Colors.white.withAlpha(200),
                            size: 16,
                          ),
                          const SizedBox(width: 4),
                          Text(
                            tag['tag'] as String,
                            style: GoogleFonts.manrope(
                              fontSize: 14, color: Colors.white,
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                          const SizedBox(width: 8),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                            decoration: BoxDecoration(
                              color: Colors.white.withAlpha(30),
                              borderRadius: BorderRadius.circular(10),
                            ),
                            child: Text(
                              tag['count'] as String,
                              style: GoogleFonts.manrope(
                                fontSize: 11, color: AppTheme.gold,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
          const SizedBox(height: 24),

          // Trending Now section
          FadeTransition(
            opacity: Tween<double>(begin: 0.0, end: 1.0).animate(
              CurvedAnimation(parent: entryAnimController, curve: const Interval(0.5, 0.75, curve: Curves.easeOutCubic)),
            ),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Row(
                children: [
                  Container(
                    width: 3, height: 20,
                    decoration: BoxDecoration(
                      gradient: const LinearGradient(
                        colors: [AppTheme.blueAccent, AppTheme.blueAccentLight],
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                      ),
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Icon(
                    Icons.trending_up_rounded,
                    color: AppTheme.blueAccentLight, size: 18,
                  ),
                  const SizedBox(width: 6),
                  Text(
                    'Trending Now',
                    style: GoogleFonts.manrope(
                      fontSize: 16, fontWeight: FontWeight.w800,
                      color: Colors.white,
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          // Trending grid with stagger animations
          SizedBox(
            height: trendingVideos.length * 180,
            child: DiscoverTrendingGridWidget(
              videos: trendingVideos,
              formatCount: formatCount,
            ),
          ),
          const SizedBox(height: 100),
        ],
      ),
    );
  }
}

class _RecentSearches extends StatelessWidget {
  final List<String> searches;
  final void Function(String) onTap;

  const _RecentSearches({required this.searches, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16),
          child: Text(
            'Recent Searches',
            style: GoogleFonts.manrope(
              fontSize: 14,
              fontWeight: FontWeight.w700,
              color: AppTheme.textSecondary,
            ),
          ),
        ),
        const SizedBox(height: 8),
        ...searches.map(
          (s) => ListTile(
            leading: const Icon(
              Icons.history_rounded,
              color: AppTheme.textMuted,
              size: 20,
            ),
            title: Text(
              s,
              style: GoogleFonts.manrope(fontSize: 14, color: Colors.white),
            ),
            onTap: () => onTap(s),
          ),
        ),
      ],
    );
  }
}

class _SearchResults extends StatelessWidget {
  final TabController tabController;
  final List<VideoModel> videos;
  final List<UserModel> users;
  final List<String> hashtags;
  final bool isLoading;
  final String Function(int) formatCount;

  const _SearchResults({
    required this.tabController,
    required this.videos,
    required this.users,
    required this.hashtags,
    required this.isLoading,
    required this.formatCount,
  });

  @override
  Widget build(BuildContext context) {
    if (isLoading) {
      return const Center(
        child: CircularProgressIndicator(color: AppTheme.primary),
      );
    }
    return Column(
      children: [
        TabBar(
          controller: tabController,
          indicatorColor: AppTheme.primary,
          labelColor: Colors.white,
          unselectedLabelColor: AppTheme.textMuted,
          tabs: const [
            Tab(text: 'Videos'),
            Tab(text: 'Users'),
            Tab(text: 'Hashtags'),
          ],
        ),
        Expanded(
          child: TabBarView(
            controller: tabController,
            children: [
              videos.isEmpty
                  ? Center(
                      child: Text(
                        'No videos found',
                        style: GoogleFonts.manrope(color: AppTheme.textMuted),
                      ),
                    )
                  : GridView.builder(
                      padding: const EdgeInsets.all(8),
                      gridDelegate:
                          const SliverGridDelegateWithFixedCrossAxisCount(
                            crossAxisCount: 3,
                            crossAxisSpacing: 2,
                            mainAxisSpacing: 2,
                            childAspectRatio: 9 / 16,
                          ),
                      itemCount: videos.length,
                      itemBuilder: (ctx, i) => CachedNetworkImage(
                        imageUrl: videos[i].thumbnailUrl ?? '',
                        fit: BoxFit.cover,
                        placeholder: (_, __) =>
                            Container(color: AppTheme.surfaceVariant),
                      ),
                    ),
              users.isEmpty
                  ? Center(
                      child: Text(
                        'No users found',
                        style: GoogleFonts.manrope(color: AppTheme.textMuted),
                      ),
                    )
                  : ListView.builder(
                      itemCount: users.length,
                      itemBuilder: (ctx, i) {
                        final user = users[i];
                        return ListTile(
                          leading: CircleAvatar(
                            backgroundImage: user.avatarUrl != null
                                ? NetworkImage(user.avatarUrl!)
                                : null,
                            child: user.avatarUrl == null
                                ? const Icon(Icons.person_rounded)
                                : null,
                          ),
                          title: Text(
                            user.displayName,
                            style: GoogleFonts.manrope(
                              color: Colors.white,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          subtitle: Text(
                            '@${user.username}',
                            style: GoogleFonts.manrope(
                              color: AppTheme.textMuted,
                              fontSize: 12,
                            ),
                          ),
                        );
                      },
                    ),
              hashtags.isEmpty
                  ? Center(
                      child: Text(
                        'No hashtags found',
                        style: GoogleFonts.manrope(color: AppTheme.textMuted),
                      ),
                    )
                  : ListView.builder(
                      itemCount: hashtags.length,
                      itemBuilder: (ctx, i) => ListTile(
                        leading: Container(
                          width: 40,
                          height: 40,
                          decoration: BoxDecoration(
                            color: AppTheme.surfaceVariant,
                            shape: BoxShape.circle,
                          ),
                          child: const Icon(
                            Icons.tag_rounded,
                            color: AppTheme.primary,
                            size: 20,
                          ),
                        ),
                        title: Text(
                          hashtags[i],
                          style: GoogleFonts.manrope(
                            color: Colors.white,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                    ),
            ],
          ),
        ),
      ],
    );
  }
}
