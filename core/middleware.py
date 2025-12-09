# core/middleware.py
class NoStoreForAuthMiddleware:
    """
    Adds Cache-Control/Pragma/Expires headers to prevent browser caching
    of pages while a user is authenticated (so Back won’t show old content after logout).
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # If the user is authenticated OR the path looks like a protected app page,
        # force no-store. (You can adjust the condition to your needs.)
        if request.user.is_authenticated or request.path.startswith(("/", "/chapters", "/api/")):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response
