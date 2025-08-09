// Universal Loading Screen Functionality
class UniversalLoader {
    constructor(options = {}) {
        this.duration = options.duration || 1500;
        this.loadingText = options.loadingText || 'Loading your banking experience...';
        this.pageTitle = options.pageTitle || 'Beta Bank';
        this.fadeOutDuration = 500;
        
        this.init();
    }
    
    init() {
        // Only initialize if loader element exists
        const loader = document.getElementById('universalLoader');
        if (loader) {
            this.show();
        }
    }
    
    show() {
        const loader = document.getElementById('universalLoader');
        if (!loader) return;
        
        // Update loading text if provided
        const loadingTextElement = loader.querySelector('.loading-text');
        if (loadingTextElement && this.loadingText) {
            loadingTextElement.textContent = this.loadingText;
        }
        
        // Auto-hide after duration
        setTimeout(() => {
            this.hide();
        }, this.duration);
    }
    
    hide() {
        const loader = document.getElementById('universalLoader');
        if (!loader) return;
        
        // Fade out
        loader.style.opacity = '0';
        
        setTimeout(() => {
            loader.style.display = 'none';
            this.onLoadingComplete();
        }, this.fadeOutDuration);
    }
    
    onLoadingComplete() {
        // Add fade-in animation to main content
        const mainContent = document.querySelector('.dashboard-container, #mainLanding, .main-content');
        if (mainContent) {
            mainContent.classList.add('page-fade-in');
        }
        
        // Initialize any page-specific functionality
        if (typeof window.onPageReady === 'function') {
            window.onPageReady();
        }
        
        // Emit custom event
        document.dispatchEvent(new CustomEvent('pageLoaded', {
            detail: { timestamp: Date.now() }
        }));
    }
    
    // Static method to create loader HTML
    static createLoaderHTML(options = {}) {
        const loadingText = options.loadingText || 'Loading your banking experience...';
        const pageTitle = options.pageTitle || 'Beta Bank';
        
        return `
        <div id="universalLoader" class="fixed inset-0 bg-gradient-to-br from-blue-600 via-blue-700 to-blue-800 flex items-center justify-center z-[60]">
            <div class="text-center text-white">
                <!-- Loading Spinner -->
                <div class="relative w-20 h-20 mx-auto mb-6">
                    <!-- Outer Ring -->
                    <div class="absolute inset-0 border-4 border-white/20 rounded-full"></div>
                    <!-- Spinning Ring -->
                    <div class="absolute inset-0 border-4 border-transparent border-t-white rounded-full animate-spin-slow"></div>
                    <!-- Inner Pulsing Circle -->
                    <div class="absolute inset-2 bg-white/10 rounded-full animate-pulse-scale flex items-center justify-center">
                        <span class="text-white font-bold text-xl">B</span>
                    </div>
                </div>
                
                <!-- Loading Text -->
                <h2 class="text-xl font-semibold mb-4">${pageTitle}</h2>
                <p class="text-blue-200 mb-6 loading-text">${loadingText}</p>
                
                <!-- Loading Dots -->
                <div class="flex justify-center space-x-2">
                    <div class="w-2 h-2 bg-white rounded-full animate-loading-dots" style="animation-delay: 0s;"></div>
                    <div class="w-2 h-2 bg-white rounded-full animate-loading-dots" style="animation-delay: 0.2s;"></div>
                    <div class="w-2 h-2 bg-white rounded-full animate-loading-dots" style="animation-delay: 0.4s;"></div>
                    <div class="w-2 h-2 bg-white rounded-full animate-loading-dots" style="animation-delay: 0.6s;"></div>
                </div>
            </div>
        </div>`;
    }
}

// Auto-initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    // Check if we're on the index page (has splash screen)
    const splashScreen = document.getElementById('splashScreen');
    const isIndexPage = splashScreen !== null;
    
    // Different timing for index page vs other pages
    const duration = isIndexPage ? 1500 : 1500;
    
    // Initialize universal loader
    window.universalLoader = new UniversalLoader({ duration });
});

// Export for manual initialization if needed
if (typeof module !== 'undefined' && module.exports) {
    module.exports = UniversalLoader;
}
