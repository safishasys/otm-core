const path = require('node:path');
const fs = require('node:fs');
const webpack = require('webpack');
const Css = require('mini-css-extract-plugin');
const Tracker = require('webpack-bundle-tracker');
const {globSync} = require('glob');
const d = file => path.resolve(__dirname,file);
const alias = { reverse: d('assets/js/shim/reverse.js'), querystring:'querystring-es3' };
const entry = {};
const base = 'js/treemap/base';
for (const file of globSync('opentreemap/*/js/src/*.js')) {
  const key = 'js/'+file.split('/')[1]+'/'+path.basename(file,'.js');
  entry[key] = key === base ? d(file) : { import:d(file), dependOn:base };
}
for (const dir of globSync('opentreemap/*/js/src/*',{nodir:false})) {
  if (fs.statSync(dir).isDirectory()) alias[dir.split('/')[1]+'/'+path.basename(dir)] = d(dir);
}
for (const [key,file] of Object.entries({
  leafletbing:'leaflet.bing',utfgrid:'leaflet.utfgrid',typeahead:'typeahead.jquery',
  bootstrap:'bootstrap',jqueryFileUpload:'jquery.fileupload',jqueryIframeTransport:'jquery.iframe-transport',
  jqueryUiWidget:'jquery.ui.widget',ionRangeSlider:'ion.rangeSlider','bootstrap-datepicker':'bootstrap-datepicker',
  'bootstrap-multiselect':'bootstrap-multiselect',jscolor:'jscolor'
})) alias[key] = d('assets/js/shim/'+file+'.js');
module.exports = {
  mode:'production',entry,output:{path:d('static'),filename:'[name]-[contenthash:12].js',publicPath:'/static/'},
  resolve:{alias,modules:[d('assets/js/vendor'),d('node_modules'),...globSync('opentreemap/*/js/vendor').map(d),'node_modules']},
  module:{rules:[
    {include:[alias['bootstrap-datepicker'],alias['bootstrap-multiselect']],loader:'imports-loader',options:{type:'commonjs',imports:'single bootstrap Bootstrap'}},
    {include:[alias.reverse],use:[{loader:'imports-loader',options:{wrapper:'window'}},{loader:'exports-loader',options:{type:'commonjs',exports:'single Urls'}}]},
    {test:/\.s?css$/,use:[Css.loader,'css-loader',{loader:'postcss-loader',options:{postcssOptions:{plugins:['autoprefixer']}}},{loader:'sass-loader',options:{sassOptions:{silenceDeprecations:['import','global-builtin','color-functions','slash-div']}}}]},
    {test:/\.(woff2?|eot|ttf|svg|png|jpe?g|gif)$/,type:'asset'}
  ]},
  plugins:[new webpack.ProvidePlugin({jQuery:'jquery','window.jQuery':'jquery',L:'leaflet',process:'process/browser'}),
    new Css({filename:'css/[name]-[contenthash:12].css'}),
    new Tracker({path:d('static'),filename:'webpack-stats.json'})],
  optimization:{minimize:false},stats:'errors-warnings'
};
