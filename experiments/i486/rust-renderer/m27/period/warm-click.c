/* Wait for the launch link to paint, then issue the same XTEST click to
 * either browser. The serial marker excludes process startup. */
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <xcb/xcb.h>

/* The benchmark links to the archived Buildroot libxcb-xtest. */
extern xcb_void_cookie_t xcb_test_fake_input_checked(xcb_connection_t *,
    uint8_t type, uint8_t detail, uint32_t time, xcb_window_t root,
    int16_t x, int16_t y, uint8_t device);

static int ready(xcb_connection_t *connection, xcb_window_t root)
{
    enum { first_y = 60, strip_height = 140, pixel_bytes = 4 };
    const xcb_get_image_cookie_t request = xcb_get_image(
        connection, XCB_IMAGE_FORMAT_Z_PIXMAP, root, 75, first_y, 1, strip_height, UINT32_MAX);
    xcb_get_image_reply_t *reply = xcb_get_image_reply(connection, request, NULL);
    if (!reply) {
        return 0;
    }
    int solid = xcb_get_image_data_length(reply) == strip_height * pixel_bytes;
    const uint8_t *data = xcb_get_image_data(reply);
    for (int row = 0; solid && row < strip_height; row++) {
        uint32_t pixel;
        memcpy(&pixel, data + row * pixel_bytes, sizeof pixel);
        solid = (pixel & UINT32_C(0x00ffffff)) == UINT32_C(0x000c57a9);
    }
    free(reply);
    return solid;
}

static int inject(xcb_connection_t *connection, xcb_window_t root,
                  uint8_t event, uint8_t detail, int16_t x, int16_t y)
{
    xcb_void_cookie_t request = xcb_test_fake_input_checked(
        connection, event, detail, XCB_CURRENT_TIME, root, x, y, 0);
    xcb_generic_error_t *error = xcb_request_check(connection, request);
    if (!error) {
        return 1;
    }
    fprintf(stderr, "XTEST event %u failed with X error %u\n", event, error->error_code);
    free(error);
    return 0;
}

int main(int argc, char **argv)
{
    if (argc != 3) {
        return 2;
    }
    xcb_connection_t *connection = xcb_connect(NULL, NULL);
    if (xcb_connection_has_error(connection)) {
        fputs("Could not connect to benchmark X server\n", stderr);
        xcb_disconnect(connection);
        return 1;
    }
    const xcb_window_t root = xcb_setup_roots_iterator(xcb_get_setup(connection)).data->root;

    const struct timespec pause = {0, 150000000};
    unsigned ready_checks = 0;
    for (unsigned retry = 0; retry < 1000; retry++) {
        ready_checks = ready(connection, root) ? ready_checks + 1 : 0;
        if (ready_checks < 12) {
            nanosleep(&pause, NULL);
            continue;
        }
        if (!inject(connection, root, XCB_MOTION_NOTIFY, 0, 75, 100)) {
            break;
        }
        printf("WARM_BEGIN %s %s\n", argv[1], argv[2]);
        fflush(stdout);
        int ok = inject(connection, root, XCB_BUTTON_PRESS, 1, 0, 0) &&
                 inject(connection, root, XCB_BUTTON_RELEASE, 1, 0, 0);
        xcb_disconnect(connection);
        return ok ? 0 : 1;
    }
    xcb_disconnect(connection);
    fputs("Launch link did not become ready\n", stderr);
    return 1;
}
