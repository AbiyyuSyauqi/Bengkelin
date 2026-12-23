from math import cos, radians, sin, tan
from pathlib import Path

import moderngl
import numpy as np
from PIL import Image


MODEL = Path(__file__).resolve().parents[1] / 'assets' / 'avanza' / 'Toyota Avanza 2019.obj'
DEFAULT_YAW = .91
DEFAULT_PITCH = .17

VERTEX = """
#version 330
in vec3 point;
in vec3 normal;
in vec4 surface;
out vec3 position;
out vec3 direction;
out vec4 material;
uniform mat4 camera;
uniform vec2 shift;
void main() {
    position = point;
    direction = normal;
    material = surface;
    gl_Position = camera * vec4(point, 1.0);
    gl_Position.xy += shift * gl_Position.w;
}
"""

MATERIAL = """
#version 330
in vec3 position;
in vec3 direction;
in vec4 material;
uniform vec3 eye;
out vec4 output_color;

float panel(vec3 ray, vec3 center, float sharpness) {
    return pow(max(dot(ray, normalize(center)), 0.0), sharpness);
}
void main() {
    vec3 n = normalize(direction) * (gl_FrontFacing ? 1.0 : -1.0);
    vec3 v = normalize(eye - position);
    vec3 reflected = reflect(-v, n);
    float base = .16
        + .64 * max(dot(n, normalize(vec3(-.35, .85, .57))), 0.0)
        + .29 * max(dot(n, normalize(vec3(.70, .52, -.76))), 0.0);
    float edge = pow(1.0 - max(dot(v, n), 0.0), 3.0);
    float softbox = panel(reflected, vec3(-.27, .92, .36), 12.0)
        + .70 * panel(reflected, vec3(.49, .61, -.66), 21.0)
        + .20 * panel(reflected, vec3(.88, .32, .48), 25.0);
    vec3 glow = vec3(1.0, .76, .78) * softbox * (.055 + material.w * .46);
    vec3 rim = vec3(.20, .035, .052) * edge * max(n.y + .45, .1);
    vec3 linear_color = material.rgb * base + glow + rim;
    vec3 color = pow(clamp(linear_color, 0., 1.), vec3(.4545));
    output_color = vec4(color, 1.0);
}
"""

SKY_VERTEX = """
#version 330
out vec2 screen;
void main() {
    screen = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)) * 2.0 - 1.0;
    gl_Position = vec4(screen, 0.0, 1.0);
}
"""

STUDIO = """
#version 330
in vec2 screen;
out vec4 output_color;
uniform vec3 eye;
uniform vec3 ahead;
uniform vec3 right;
uniform vec3 up;
uniform vec2 fov_scale;
uniform vec2 shift;

void main() {
    vec2 local = screen - shift + vec2(0., .13);
    float light = exp(-2.45 * dot(local * vec2(.9, 1.), local * vec2(.9, 1.)));
    vec3 color = vec3(.074, .040, .056) + vec3(.105, .028, .049) * light;
    vec2 uv = (screen - shift) * fov_scale;
    vec3 ray = ahead + right * uv.x + up * uv.y;
    if (ray.y < -.001) {
        vec3 hit = eye + ray * (-eye.y / ray.y);
        float floor_light = exp(-.055 * dot(hit.xz, hit.xz));
        float soft_shadow = exp(-2.5 * dot(hit.xz / vec2(1.22, 2.25), hit.xz / vec2(1.22, 2.25)));
        vec2 wheel = (abs(hit.xz - vec2(0., .14)) - vec2(.78, 1.45)) / vec2(.24, .39);
        float contact = exp(-dot(wheel, wheel));
        float edge = smoothstep(0., 1.0, -ray.y * 4.);
        color += edge * (vec3(.072, .051, .060) * floor_light - vec3(.125, .057, .075) * soft_shadow - vec3(.064, .025, .032) * contact);
    }
    output_color = vec4(max(color, vec3(.029)), 1.);
}
"""


def materials_from(path):
    colors = {}
    name = ''
    with path.open(encoding='utf-8') as source:
        for line in source:
            kind, _, data = line.strip().partition(' ')
            if kind == 'newmtl':
                name = data
            elif kind == 'Kd':
                colors[name] = (*map(float, data.split()), .1)

    finishes = {
        'Super_White_II_(040)': (.45, .009, .027, .26),
        'Glass': (.014, .021, .033, .49),
        '[Translucent_Glass_Blue]': (.020, .029, .047, .42),
        'Paint1': (.021, .020, .023, .20),
        '<auto>10': (.32, .32, .37, .37),
        'Foregrou': (.018, .017, .020, .08),
        'vehicle-reflector-seamless-pattern-illustration-web-42463761_(4': (.29, .011, .018, .2),
    }
    for metal in ('Chrome', 'chrome_1', 'chrome_2', 'rims1', 'silver'):
        finishes[metal] = (*colors[metal][:3], .52)
    colors.update(finishes)
    return colors


def obj_index(reference, length):
    index = int(reference)
    return index - 1 if index > 0 else length + index


def load_vertices(path):
    colors = materials_from(path.with_suffix('.mtl'))
    vertices, normals, triangles, finishes = [], [], [], []
    finish = (.2, .2, .2, .1)
    with path.open(encoding='utf-8') as source:
        for line in source:
            kind, _, data = line.strip().partition(' ')
            if kind == 'v':
                vertices.append(tuple(map(float, data.split()[:3])))
            elif kind == 'vn':
                normals.append(tuple(map(float, data.split())))
            elif kind == 'usemtl':
                finish = colors.get(data, (.2, .2, .2, .1))
            elif kind == 'f':
                face = []
                for item in data.split():
                    point, _, normal = item.split('/')
                    face.append((obj_index(point, len(vertices)), obj_index(normal, len(normals))))
                for index in range(1, len(face) - 1):
                    triangles.extend((face[0], face[index], face[index + 1]))
                    finishes.extend((finish,) * 3)

    points = np.asarray(vertices, dtype='f4')
    low, high = points.min(axis=0), points.max(axis=0)
    points -= ((low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2)
    faces = np.asarray(triangles, dtype=np.int32)
    return np.column_stack((points[faces[:, 0]], np.asarray(normals, dtype='f4')[faces[:, 1]],
                            np.asarray(finishes, dtype='f4')))


class AvanzaRenderer:
    def __init__(self, vertices=None):
        if vertices is None:
            vertices = load_vertices(MODEL)
        try:
            self.context = moderngl.create_standalone_context(require=330)
        except moderngl.Error as error:
            raise RuntimeError('OpenGL 3.3 tidak tersedia.') from error
        self.body_program = self.context.program(vertex_shader=VERTEX, fragment_shader=MATERIAL)
        self.studio_program = self.context.program(vertex_shader=SKY_VERTEX, fragment_shader=STUDIO)
        self.buffer = self.context.buffer(vertices.tobytes())
        self.mesh = self.context.vertex_array(self.body_program, [(self.buffer, '3f 3f 4f', 'point', 'normal', 'surface')])
        self.studio = self.context.vertex_array(self.studio_program, [])
        self.frame = None
        self.resolve = None

    def resize(self, size):
        if self.frame is None or size != self.frame.size:
            if self.frame is not None:
                self.release_frame()
            samples = min(4, self.context.max_samples)
            color = self.context.renderbuffer(size, components=4, samples=samples)
            depth = self.context.depth_renderbuffer(size, samples=samples)
            self.frame = self.context.framebuffer(color_attachments=[color], depth_attachment=depth)
            self.resolve = self.context.simple_framebuffer(size, components=4)

    def frame_image(self, size, yaw=DEFAULT_YAW, pitch=DEFAULT_PITCH, zoom=1., anchor=(0., 0.)):
        self.resize(size)
        aspect = size[0] / size[1]
        scale = tan(radians(36) / 2)
        target = np.array([0., .78, 0.])
        radius = 5.75 * max(1., 1.23 / aspect) / zoom
        eye = target + radius * np.array([sin(yaw) * cos(pitch), sin(pitch), cos(yaw) * cos(pitch)])
        ahead = (target - eye) / radius
        right = np.cross(ahead, (0., 1., 0.))
        right /= np.linalg.norm(right)
        up = np.cross(right, ahead)
        rotation = np.stack((right, up, -ahead))
        view = np.eye(4, dtype='f4')
        view[:3, :3] = rotation
        view[:3, 3] = -rotation @ eye
        near, far = .15, 40.
        projection = np.array(((1 / (aspect * scale), 0, 0, 0), (0, 1 / scale, 0, 0),
                               (0, 0, -(far + near) / (far - near), -2 * far * near / (far - near)),
                               (0, 0, -1, 0)), dtype='f4')

        self.frame.use()
        self.frame.clear(0., 0., 0., 1.)
        self.context.disable(moderngl.DEPTH_TEST)
        self.studio_program['eye'].value = tuple(eye)
        self.studio_program['ahead'].value = tuple(ahead)
        self.studio_program['right'].value = tuple(right)
        self.studio_program['up'].value = tuple(up)
        self.studio_program['fov_scale'].value = (aspect * scale, scale)
        self.studio_program['shift'].value = anchor
        self.studio.render(mode=moderngl.TRIANGLES, vertices=3)
        self.context.enable(moderngl.DEPTH_TEST)
        self.body_program['camera'].write((projection @ view).T.tobytes())
        self.body_program['eye'].value = tuple(eye)
        self.body_program['shift'].value = anchor
        self.mesh.render(mode=moderngl.TRIANGLES)
        self.context.copy_framebuffer(self.resolve, self.frame)
        pixels = self.resolve.read(components=3, alignment=1)
        return Image.frombytes('RGB', size, pixels, 'raw', 'RGB', 0, -1)

    def release_frame(self):
        for frame in (self.frame, self.resolve):
            for attachment in (*frame.color_attachments, frame.depth_attachment):
                attachment.release()
            frame.release()
        self.frame = None
        self.resolve = None

    def close(self):
        if self.frame is not None:
            self.release_frame()
        for resource in (self.mesh, self.studio, self.buffer, self.body_program, self.studio_program, self.context):
            resource.release()
