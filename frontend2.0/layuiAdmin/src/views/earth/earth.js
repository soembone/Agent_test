var ROOT_PATH = '../../../../assets/images';  // 改为本地资源路径

var chartDom = document.getElementById('earth');
var myChart = echarts.init(chartDom);
var option;

option = {
    backgroundColor: '#000',
    globe: {
        baseTexture: ROOT_PATH + '/world.topo.bathy.200401.jpg',
        heightTexture: ROOT_PATH + '/world.topo.bathy.200401.jpg',
        environment: ROOT_PATH + '/starfield.jpg',
        displacementScale: 0.04,
        shading: 'realistic',
        realisticMaterial: {
            roughness: 0.9
        },
        postEffect: {
            enable: true
        },
        light: {
            main: {
                intensity: 5,
                shadow: true
            },
            ambientCubemap: {
                texture: ROOT_PATH + '/pisa.hdr',
                diffuseIntensity: 0.2
            }
        }
    }
};

option && myChart.setOption(option);